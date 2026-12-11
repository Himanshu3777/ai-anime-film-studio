import structlog
from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, LipSyncAdapter, GenerationResult
from ..models.project import Scene, Dialogue
from ..services.tts import TTSService
from ..core.config import settings

logger = structlog.get_logger()


class LipSyncService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.lipsync_adapter: Optional[LipSyncAdapter] = None
        self.tts_service = TTSService(db)
    
    def _get_lipsync_adapter(self) -> LipSyncAdapter:
        if self.lipsync_adapter is None:
            provider_name = settings.DEFAULT_LIPSYNC_PROVIDER
            adapter = provider_registry.get_lipsync(provider_name)
            if adapter is None:
                raise ValueError(f"LipSync provider '{provider_name}' not configured")
            self.lipsync_adapter = adapter
        return self.lipsync_adapter
    
    async def sync_scene(self, scene_id: UUID) -> GenerationResult:
        scene = await self._get_scene(scene_id)
        if not scene:
            return GenerationResult(success=False, error="Scene not found")
        
        if not scene.generated_video_url:
            return GenerationResult(success=False, error="Scene video not generated")
        
        adapter = self._get_lipsync_adapter()
        
        dialogues = await self._get_scene_dialogues(scene_id)
        
        if not dialogues:
            scene.lip_synced_video_url = scene.generated_video_url
            scene.status = "lipsync_completed"
            await self.db.commit()
            return GenerationResult(success=True, data=scene.generated_video_url)
        
        if len(dialogues) == 1:
            return await self._sync_single_speaker(adapter, scene, dialogues[0])
        else:
            return await self._sync_multiple_speakers(adapter, scene, dialogues)
    
    async def _sync_single_speaker(
        self,
        adapter: LipSyncAdapter,
        scene: Scene,
        dialogue: Dialogue
    ) -> GenerationResult:
        if not dialogue.audio_url:
            return GenerationResult(success=False, error="Dialogue audio not generated")
        
        result = await adapter.sync(
            video_url=scene.generated_video_url,
            audio_url=dialogue.audio_url.replace("file://", "")
        )
        
        if result.success:
            scene.lip_synced_video_url = result.data
            scene.status = "lipsync_completed"
            scene.provider_metadata = {
                **scene.provider_metadata,
                "lipsync": result.metadata
            }
            await self.db.commit()
            
            logger.info(
                "scene_lipsync_completed",
                scene_id=str(scene.id),
                url=result.data
            )
        
        return result
    
    async def _sync_multiple_speakers(
        self,
        adapter: LipSyncAdapter,
        scene: Scene,
        dialogues: List[Dialogue]
    ) -> GenerationResult:
        current_video = scene.generated_video_url
        
        for dialogue in dialogues:
            if not dialogue.audio_url:
                continue
            
            result = await adapter.sync(
                video_url=current_video,
                audio_url=dialogue.audio_url.replace("file://", "")
            )
            
            if result.success:
                current_video = result.data
            else:
                logger.warning(
                    "lipsync_dialogue_failed",
                    dialogue_id=str(dialogue.id),
                    error=result.error
                )
                return result
        
        scene.lip_synced_video_url = current_video
        scene.status = "lipsync_completed"
        scene.provider_metadata = {
            **scene.provider_metadata,
            "lipsync": "multi_speaker_completed"
        }
        await self.db.commit()
        
        logger.info(
            "scene_lipsync_multi_completed",
            scene_id=str(scene.id),
            url=current_video
        )
        
        return GenerationResult(success=True, data=current_video)
    
    async def sync_all_scenes(self, project_id: UUID) -> List[GenerationResult]:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        scenes = list(result.scalars().all())
        
        results = []
        for scene in scenes:
            if scene.generated_video_url:
                scene.status = "lipsync_processing"
                await self.db.commit()
                
                result = await self.sync_scene(scene.id)
                results.append(result)
            else:
                results.append(GenerationResult(success=False, error="No video for scene"))
        
        return results
    
    async def _get_scene(self, scene_id: UUID) -> Optional[Scene]:
        result = await self.db.execute(
            select(Scene).where(Scene.id == scene_id)
        )
        return result.scalar_one_or_none()
    
    async def _get_scene_dialogues(self, scene_id: UUID) -> List[Dialogue]:
        result = await self.db.execute(
            select(Dialogue).where(Dialogue.scene_id == scene_id).order_by(Dialogue.start_time)
        )
        return list(result.scalars().all())