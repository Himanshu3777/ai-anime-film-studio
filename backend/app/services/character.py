import structlog
from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, ImageGenerationAdapter, GenerationResult
from ..models.project import Character, Project, ProjectStatus
from ..core.config import settings

logger = structlog.get_logger()


class CharacterService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.image_adapter: Optional[ImageGenerationAdapter] = None
    
    def _get_image_adapter(self) -> ImageGenerationAdapter:
        if self.image_adapter is None:
            provider_name = settings.DEFAULT_IMAGE_PROVIDER
            adapter = provider_registry.get_image_generator(provider_name)
            if adapter is None:
                raise ValueError(f"Image provider '{provider_name}' not configured")
            self.image_adapter = adapter
        return self.image_adapter
    
    async def generate_references(
        self,
        character_id: UUID,
        num_images: int = 5
    ) -> GenerationResult:
        character = await self._get_character(character_id)
        if not character:
            return GenerationResult(success=False, error="Character not found")
        
        adapter = self._get_image_adapter()
        
        prompt = self._build_reference_prompt(character)
        
        result = await adapter.generate_character_references(
            character_description=prompt,
            num_images=num_images,
            base_seed=hash(character.name) % 10000
        )
        
        if result.success and result.data:
            character.reference_images = result.data
            character.lora_training_status = "references_ready"
            await self.db.commit()
            
            logger.info(
                "character_references_generated",
                character_id=str(character_id),
                count=len(result.data)
            )
        
        return result
    
    def _build_reference_prompt(self, character: Character) -> str:
        features = character.consistent_features
        return (
            f"Anime character reference sheet, {character.name}, "
            f"{character.age} years old, {character.gender}, "
            f"{character.description}, "
            f"hair: {features.get('hair_color', '')} {features.get('hair_style', '')}, "
            f"eyes: {features.get('eye_color', '')} {features.get('eye_shape', '')}, "
            f"clothing: {character.clothing}, "
            f"high quality anime style, detailed, consistent character design, "
            f"multiple angles: front, 3/4, profile, close-up, back view"
        )
    
    async def train_lora(self, character_id: UUID) -> GenerationResult:
        character = await self._get_character(character_id)
        if not character:
            return GenerationResult(success=False, error="Character not found")
        
        if not character.reference_images:
            return GenerationResult(success=False, error="No reference images available")
        
        adapter = self._get_image_adapter()
        
        character.lora_training_status = "training"
        await self.db.commit()
        
        result = await adapter.train_lora(
            character_name=character.name,
            reference_images=character.reference_images,
            steps=1000,
            learning_rate=0.0004
        )
        
        if result.success:
            character.lora_model_id = result.data
            character.lora_training_status = "completed"
            await self.db.commit()
            
            logger.info(
                "character_lora_trained",
                character_id=str(character_id),
                lora_id=result.data
            )
        else:
            character.lora_training_status = "failed"
            await self.db.commit()
        
        return result
    
    async def get_character_consistency_prompt(self, character_id: UUID) -> str:
        character = await self._get_character(character_id)
        if not character:
            return ""
        
        features = character.consistent_features
        return (
            f"Character: {character.name}, "
            f"{character.age}yo {character.gender}, "
            f"hair: {features.get('hair_color', '')} {features.get('hair_style', '')}, "
            f"eyes: {features.get('eye_color', '')} {features.get('eye_shape', '')}, "
            f"clothing: {character.clothing}, "
            f"face: {character.description}"
        )
    
    async def _get_character(self, character_id: UUID) -> Optional[Character]:
        result = await self.db.execute(
            select(Character).where(Character.id == character_id)
        )
        return result.scalar_one_or_none()
    
    async def get_project_characters(self, project_id: UUID) -> List[Character]:
        result = await self.db.execute(
            select(Character).where(Character.project_id == project_id)
        )
        return list(result.scalars().all())
    
    async def setup_default_characters(self, project_id: UUID) -> List[Character]:
        characters = []
        for char_config in settings.DEFAULT_CHARACTERS:
            character = Character(
                project_id=project_id,
                name=char_config["name"],
                age=char_config["age"],
                gender=char_config["gender"],
                description=char_config["description"],
                personality=char_config["personality"],
                voice_profile=char_config["voice_profile"],
                clothing=char_config["clothing"],
                consistent_features=char_config["consistent_features"]
            )
            self.db.add(character)
            characters.append(character)
        
        await self.db.commit()
        for c in characters:
            await self.db.refresh(c)
        
        return characters