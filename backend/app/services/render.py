import structlog
from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, VideoRenderAdapter, GenerationResult
from ..models.project import Project, Scene
from ..core.config import settings

logger = structlog.get_logger()


class VideoRenderService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.render_adapter: Optional[VideoRenderAdapter] = None
    
    def _get_render_adapter(self) -> VideoRenderAdapter:
        if self.render_adapter is None:
            provider_name = settings.DEFAULT_RENDER_PROVIDER
            adapter = provider_registry.get_render(provider_name)
            if adapter is None:
                raise ValueError(f"Render provider '{provider_name}' not configured")
            self.render_adapter = adapter
        return self.render_adapter
    
    async def render_final_video(self, project_id: UUID) -> GenerationResult:
        project = await self._get_project(project_id)
        if not project:
            return GenerationResult(success=False, error="Project not found")
        
        adapter = self._get_render_adapter()
        
        scenes = await self._get_project_scenes(project_id)
        
        if not scenes:
            return GenerationResult(success=False, error="No scenes to render")
        
        scene_data = self._prepare_scene_data(scenes)
        output_settings = {
            "width": project.resolution_width,
            "height": project.resolution_height,
            "fps": settings.TARGET_FPS,
        }
        
        result = await adapter.render(
            scenes=scene_data,
            output_settings=output_settings,
            template_id=settings.CREATOMATE_TEMPLATE_ID if hasattr(settings, 'CREATOMATE_TEMPLATE_ID') else None
        )
        
        if result.success:
            project.final_video_url = result.data
            project.status = "completed"
            await self.db.commit()
            
            logger.info(
                "final_video_rendered",
                project_id=str(project_id),
                url=result.data
            )
        
        return result
    
    def _prepare_scene_data(self, scenes: List[Scene]) -> List[Dict[str, Any]]:
        scene_data = []
        
        for scene in scenes:
            video_url = scene.lip_synced_video_url or scene.generated_video_url
            if not video_url:
                continue
            
            dialogues = []
            for dlg in scene.dialogues:
                dialogues.append({
                    "character": dlg.character_name,
                    "text": dlg.text_hindi,
                    "start": dlg.start_time - scene.start_time,
                    "end": dlg.end_time - scene.start_time
                })
            
            subtitle_text = " | ".join([f"{d['character']}: {d['text']}" for d in dialogues])
            
            bgm = self._get_background_music(scene)
            
            scene_data.append({
                "scene_number": scene.scene_number,
                "duration": scene.duration,
                "video_url": video_url.replace("file://", ""),
                "audio_url": dialogues[0].audio_url.replace("file://", "") if dialogues and dialogues[0].audio_url else None,
                "subtitle_text": subtitle_text,
                "background_music": bgm,
                "bgm_volume": 0.3
            })
        
        return scene_data
    
    def _get_background_music(self, scene: Scene) -> Optional[str]:
        scene_num = scene.scene_number
        
        music_map = {
            1: "romantic_sad_piano.mp3",
            2: "tense_dramatic_orchestral.mp3",
            3: "emotional_piano_strings.mp3",
            4: "romantic_tender_piano.mp3",
            5: "emotional_violin_piano.mp3",
            6: "hopeful_orchestral.mp3",
            7: "bittersweet_piano.mp3",
            8: "epic_emotional_ending.mp3"
        }
        
        music_file = music_map.get(scene_num)
        if music_file:
            return f"file://{settings.STORAGE_PATH}/music/{music_file}"
        return None
    
    async def _get_project(self, project_id: UUID) -> Optional[Project]:
        result = await self.db.execute(
            select(Project).where(Project.id == project_id)
        )
        return result.scalar_one_or_none()
    
    async def _get_project_scenes(self, project_id: UUID) -> List[Scene]:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        return list(result.scalars().all())
    
    async def render_long_video(
        self, 
        project_id: UUID, 
        scene_data: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        transitions: bool = True
    ) -> GenerationResult:
        """Render long video with crossfade transitions between segments"""
        adapter = self._get_render_adapter()
        
        # Add transition info to scene data
        for i, scene in enumerate(scene_data):
            if transitions and i > 0:
                scene["transition"] = "crossfade"
                scene["transition_duration"] = 0.5
            else:
                scene["transition"] = "none"
        
        result = await adapter.render(
            scenes=scene_data,
            output_settings=output_settings
        )
        
        if result.success:
            project = await self._get_project(project_id)
            if project:
                project.final_video_url = result.data
                project.status = "completed"
                await self.db.commit()
        
        return result
    
    def prepare_long_video_scene_data(self, scenes: List[Scene]) -> List[Dict[str, Any]]:
        """Prepare scene data optimized for long video rendering"""
        scene_data = []
        
        for scene in scenes:
            video_url = scene.lip_synced_video_url or scene.generated_video_url
            if not video_url:
                continue
            
            dialogues = []
            for dlg in scene.dialogues:
                dialogues.append({
                    "character": dlg.character_name,
                    "text": dlg.text_hindi,
                    "start": dlg.start_time - scene.start_time,
                    "end": dlg.end_time - scene.start_time
                })
            
            subtitle_text = " | ".join([f"{d['character']}: {d['text']}" for d in dialogues])
            bgm = self._get_background_music(scene)
            
            scene_data.append({
                "scene_number": scene.scene_number,
                "duration": scene.duration,
                "video_url": video_url.replace("file://", ""),
                "audio_url": dialogues[0].audio_url.replace("file://", "") if dialogues and dialogues[0].audio_url else None,
                "subtitle_text": subtitle_text,
                "background_music": bgm,
                "bgm_volume": 0.25,  # Lower for long videos
            })
        
        return scene_data