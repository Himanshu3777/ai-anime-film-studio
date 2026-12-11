import structlog
from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, ImageGenerationAdapter, GenerationResult
from ..models.project import Scene, Character, Project
from ..services.character import CharacterService
from ..core.config import settings

logger = structlog.get_logger()


class ImageGenerationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.image_adapter: Optional[ImageGenerationAdapter] = None
        self.character_service = CharacterService(db)
    
    def _get_image_adapter(self) -> ImageGenerationAdapter:
        if self.image_adapter is None:
            provider_name = settings.DEFAULT_IMAGE_PROVIDER
            adapter = provider_registry.get_image_generator(provider_name)
            if adapter is None:
                raise ValueError(f"Image provider '{provider_name}' not configured")
            self.image_adapter = adapter
        return self.image_adapter
    
    async def generate_scene_image(self, scene_id: UUID) -> GenerationResult:
        scene = await self._get_scene(scene_id)
        if not scene:
            return GenerationResult(success=False, error="Scene not found")
        
        adapter = self._get_image_adapter()
        
        character_refs = await self._get_character_references(scene)
        lora_ids = await self._get_character_loras(scene)
        
        prompt = self._build_image_prompt(scene, character_refs)
        
        result = await adapter.generate_image(
            prompt=prompt,
            negative_prompt=settings.DEFAULT_NEGATIVE_PROMPT if hasattr(settings, 'DEFAULT_NEGATIVE_PROMPT') else None,
            width=1080,
            height=1920,
            reference_images=character_refs[:3] if character_refs else None,
            lora_model_id=lora_ids[0] if lora_ids else None,
            seed=hash(f"{scene.project_id}-{scene.scene_number}") % 1000000,
            steps=30,
            guidance_scale=7.5
        )
        
        if result.success:
            scene.generated_image_url = result.data
            scene.status = "image_generated"
            scene.provider_metadata = {
                **scene.provider_metadata,
                "image_generation": result.metadata
            }
            await self.db.commit()
            
            logger.info(
                "scene_image_generated",
                scene_id=str(scene_id),
                url=result.data
            )
        
        return result
    
    def _build_image_prompt(self, scene: Scene, character_refs: List[str]) -> str:
        character_descriptions = []
        for sc in scene.scene_characters:
            char = sc.character
            if char:
                features = char.consistent_features
                character_descriptions.append(
                    f"{char.name}: {char.age}yo {char.gender}, "
                    f"{features.get('hair_color', '')} {features.get('hair_style', '')} hair, "
                    f"{features.get('eye_color', '')} {features.get('eye_shape', '')} eyes, "
                    f"wearing {char.clothing}, {char.description}, "
                    f"position: {sc.position}, action: {sc.action}, expression: {sc.expression}"
                )
        
        characters_text = "\n".join(character_descriptions) if character_descriptions else "No characters in scene"
        
        return (
            f"Cinematic anime scene, {scene.visual_description}\n\n"
            f"Characters:\n{characters_text}\n\n"
            f"Camera: {scene.camera_direction}\n"
            f"Lighting: {scene.lighting}\n"
            f"Background: {scene.background_prompt}\n\n"
            f"Style: {scene.project.style if scene.project else 'cinematic japanese anime'}\n"
            f"Aspect ratio: 9:16, 1080x1920\n"
            f"High quality, detailed, expressive faces, natural anime proportions, "
            f"beautiful sunset lighting, emotional atmosphere"
        )
    
    async def _get_character_references(self, scene: Scene) -> List[str]:
        refs = []
        for sc in scene.scene_characters:
            if sc.character and sc.character.reference_images:
                refs.extend(sc.character.reference_images[:2])
        return refs
    
    async def _get_character_loras(self, scene: Scene) -> List[str]:
        loras = []
        for sc in scene.scene_characters:
            if sc.character and sc.character.lora_model_id:
                loras.append(sc.character.lora_model_id)
        return loras
    
    async def _get_scene(self, scene_id: UUID) -> Optional[Scene]:
        result = await self.db.execute(
            select(Scene)
            .where(Scene.id == scene_id)
        )
        return result.scalar_one_or_none()
    
    async def generate_all_scene_images(self, project_id: UUID) -> List[GenerationResult]:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        scenes = list(result.scalars().all())
        
        results = []
        for scene in scenes:
            scene.status = "image_generating"
            await self.db.commit()
            
            result = await self.generate_scene_image(scene.id)
            results.append(result)
        
        return results