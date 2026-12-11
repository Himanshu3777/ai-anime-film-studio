import structlog
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, VideoGenerationAdapter, GenerationResult
from ..models.project import Scene, Project
from ..core.config import settings

logger = structlog.get_logger()


class VideoGenerationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.video_adapter: Optional[VideoGenerationAdapter] = None
    
    def _get_video_adapter(self) -> VideoGenerationAdapter:
        if self.video_adapter is None:
            provider_name = settings.DEFAULT_VIDEO_PROVIDER
            adapter = provider_registry.get_video_generator(provider_name)
            if adapter is None:
                raise ValueError(f"Video provider '{provider_name}' not configured")
            self.video_adapter = adapter
        return self.video_adapter
    
    async def generate_scene_video(self, scene_id: UUID) -> GenerationResult:
        scene = await self._get_scene(scene_id)
        if not scene:
            return GenerationResult(success=False, error="Scene not found")
        
        if not scene.generated_image_url:
            return GenerationResult(success=False, error="Scene image not generated yet")
        
        adapter = self._get_video_adapter()
        
        character_refs = await self._get_character_reference_videos(scene)
        
        prompt = self._build_video_prompt(scene)
        
        duration = min(scene.duration, 10.0)
        
        result = await adapter.generate_video(
            image_url=scene.generated_image_url,
            prompt=prompt,
            duration=duration,
            reference_images=character_refs[:3] if character_refs else None,
            motion_scale=1.0,
            camera_movement=self._extract_camera_movement(scene.camera_direction)
        )
        
        if result.success:
            if scene.duration > 10.0:
                extended_url = await self._extend_video(
                    adapter, result.data, scene, character_refs
                )
                if extended_url:
                    scene.generated_video_url = extended_url
                else:
                    scene.generated_video_url = result.data
            else:
                scene.generated_video_url = result.data
            
            scene.status = "video_generated"
            scene.provider_metadata = {
                **scene.provider_metadata,
                "video_generation": result.metadata
            }
            await self.db.commit()
            
            logger.info(
                "scene_video_generated",
                scene_id=str(scene_id),
                url=scene.generated_video_url
            )
        
        return result
    
    async def _extend_video(
        self,
        adapter: VideoGenerationAdapter,
        video_url: str,
        scene: Scene,
        character_refs: List[str]
    ) -> Optional[str]:
        remaining = scene.duration - 10.0
        current_url = video_url
        
        while remaining > 0:
            segment_duration = min(remaining, 10.0)
            prompt = self._build_video_prompt(scene, continuation=True)
            
            result = await adapter.extend_video(
                video_url=current_url,
                prompt=prompt,
                duration=segment_duration
            )
            
            if result.success:
                current_url = result.data
                remaining -= segment_duration
            else:
                logger.warning("video_extension_failed", error=result.error)
                break
        
        return current_url if current_url != video_url else None
    
    def _build_video_prompt(self, scene: Scene, continuation: bool = False) -> str:
        character_actions = []
        for sc in scene.scene_characters:
            if sc.character:
                character_actions.append(
                    f"{sc.character.name}: {sc.action}, expression: {sc.expression}"
                )
        
        actions_text = "\n".join(character_actions) if character_actions else ""
        
        base = (
            f"Anime video animation: {scene.video_prompt}\n"
            f"Scene: {scene.visual_description}\n"
            f"Camera: {scene.camera_direction}\n"
            f"Lighting: {scene.lighting}\n"
            f"Character actions:\n{actions_text}\n"
            f"Natural movement: breathing, blinking, hair swaying, clothing movement\n"
            f"Expressive facial animation, emotional acting\n"
            f"Cinematic quality, smooth motion, 30fps"
        )
        
        if continuation:
            base += "\nContinuation from previous segment, maintain continuity"
        
        return base
    
    def _extract_camera_movement(self, camera_direction: str) -> str:
        camera_direction = camera_direction.lower()
        if "zoom" in camera_direction:
            return "zoom_in" if "in" in camera_direction else "zoom_out"
        elif "pan" in camera_direction:
            return "pan"
        elif "tilt" in camera_direction:
            return "tilt"
        elif "pullback" in camera_direction or "pull back" in camera_direction:
            return "pullback"
        elif "dolly" in camera_direction:
            return "dolly"
        return "static"
    
    async def _get_character_reference_videos(self, scene: Scene) -> List[str]:
        refs = []
        for sc in scene.scene_characters:
            if sc.character and sc.character.reference_images:
                refs.extend(sc.character.reference_images[:1])
        return refs
    
    async def _get_scene(self, scene_id: UUID) -> Optional[Scene]:
        result = await self.db.execute(
            select(Scene)
            .where(Scene.id == scene_id)
        )
        return result.scalar_one_or_none()
    
    async def generate_all_scene_videos(self, project_id: UUID) -> List[GenerationResult]:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        scenes = list(result.scalars().all())
        
        results = []
        for scene in scenes:
            if scene.generated_image_url:
                scene.status = "video_generating"
                await self.db.commit()
                
                result = await self.generate_scene_video(scene.id)
                results.append(result)
            else:
                results.append(GenerationResult(success=False, error="No image for scene"))
        
        return results