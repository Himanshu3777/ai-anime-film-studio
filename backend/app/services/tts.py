import structlog
import os
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, TTSAdapter, GenerationResult
from ..models.project import Dialogue, Character, Scene
from ..core.config import settings

logger = structlog.get_logger()


class TTSService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.tts_adapter: Optional[TTSAdapter] = None
        self.output_dir = settings.OUTPUT_PATH + "/audio"
        os.makedirs(self.output_dir, exist_ok=True)
    
    def _get_tts_adapter(self) -> TTSAdapter:
        if self.tts_adapter is None:
            provider_name = settings.DEFAULT_TTS_PROVIDER
            adapter = provider_registry.get_tts(provider_name)
            if adapter is None:
                raise ValueError(f"TTS provider '{provider_name}' not configured")
            self.tts_adapter = adapter
        return self.tts_adapter
    
    def _get_voice_id(self, character: Character) -> str:
        voice_map = {
            "young_adult_female_hindi_soft_emotional": "21m00Tcm4TlvDq8ikWAM",
            "young_adult_male_hindi_warm_emotional": "ErXwobaYiN019PkySvjV",
        }
        return voice_map.get(character.voice_profile, character.voice_profile)
    
    async def generate_dialogue_audio(self, dialogue_id: UUID) -> GenerationResult:
        dialogue = await self._get_dialogue(dialogue_id)
        if not dialogue:
            return GenerationResult(success=False, error="Dialogue not found")
        
        character = await self._get_character(dialogue.character_id)
        if not character:
            return GenerationResult(success=False, error="Character not found")
        
        adapter = self._get_tts_adapter()
        voice_id = self._get_voice_id(character)
        
        result = await adapter.synthesize(
            text=dialogue.text_hindi,
            voice_id=voice_id,
            language="hi",
            emotion=dialogue.emotion.value if dialogue.emotion else None,
            speed=1.0,
            pitch=0.0
        )
        
        if result.success:
            audio_filename = f"dialogue_{dialogue.id}.mp3"
            audio_path = os.path.join(self.output_dir, audio_filename)
            
            with open(audio_path, "wb") as f:
                f.write(result.data)
            
            dialogue.audio_url = f"file://{audio_path}"
            dialogue.tts_provider = adapter.get_provider_name()
            dialogue.tts_voice_id = voice_id
            await self.db.commit()
            
            logger.info(
                "dialogue_audio_generated",
                dialogue_id=str(dialogue_id),
                path=audio_path
            )
        
        return result
    
    async def generate_scene_audio(self, scene_id: UUID) -> List[GenerationResult]:
        scene = await self._get_scene(scene_id)
        if not scene:
            return [GenerationResult(success=False, error="Scene not found")]
        
        result = await self.db.execute(
            select(Dialogue).where(Dialogue.scene_id == scene_id).order_by(Dialogue.start_time)
        )
        dialogues = list(result.scalars().all())
        
        results = []
        for dialogue in dialogues:
            result = await self.generate_dialogue_audio(dialogue.id)
            results.append(result)
        
        return results
    
    async def generate_all_audio(self, project_id: UUID) -> List[GenerationResult]:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        scenes = list(result.scalars().all())
        
        all_results = []
        for scene in scenes:
            results = await self.generate_scene_audio(scene.id)
            all_results.extend(results)
        
        return all_results
    
    async def _get_dialogue(self, dialogue_id: UUID) -> Optional[Dialogue]:
        result = await self.db.execute(
            select(Dialogue).where(Dialogue.id == dialogue_id)
        )
        return result.scalar_one_or_none()
    
    async def _get_character(self, character_id: UUID) -> Optional[Character]:
        result = await self.db.execute(
            select(Character).where(Character.id == character_id)
        )
        return result.scalar_one_or_none()
    
    async def _get_scene(self, scene_id: UUID) -> Optional[Scene]:
        result = await self.db.execute(
            select(Scene).where(Scene.id == scene_id)
        )
        return result.scalar_one_or_none()