import structlog
from typing import Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..models.project import Project, Job, JobStatus, ProjectStatus, Scene, SceneStatus
from ..services.story import StoryService
from ..services.character import CharacterService
from ..services.image import ImageGenerationService
from ..services.video import VideoGenerationService
from ..services.tts import TTSService
from ..services.lipsync import LipSyncService
from ..services.render import VideoRenderService
from ..core.config import settings

logger = structlog.get_logger()


class JobOrchestrator:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.story_service = StoryService(db)
        self.character_service = CharacterService(db)
        self.image_service = ImageGenerationService(db)
        self.video_service = VideoGenerationService(db)
        self.tts_service = TTSService(db)
        self.lipsync_service = LipSyncService(db)
        self.render_service = VideoRenderService(db)
    
    async def create_job(
        self,
        project_id: UUID,
        job_type: str,
        total_steps: int = 0
    ) -> Job:
        job = Job(
            project_id=project_id,
            job_type=job_type,
            status=JobStatus.PENDING,
            total_steps=total_steps,
            progress=0
        )
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)
        return job
    
    async def update_job_progress(
        self,
        job_id: UUID,
        progress: int,
        current_step: Optional[str] = None,
        completed_steps: Optional[int] = None
    ):
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.progress = progress
            if current_step:
                job.current_step = current_step
            if completed_steps is not None:
                job.completed_steps = completed_steps
            await self.db.commit()
    
    async def complete_job(self, job_id: UUID, result_data: Optional[Dict] = None):
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_steps = job.total_steps
            if result_data:
                job.result_data = result_data
            await self.db.commit()
    
    async def fail_job(self, job_id: UUID, error_message: str):
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = JobStatus.FAILED
            job.error_message = error_message
            await self.db.commit()
    
    async def run_full_pipeline(self, project_id: UUID) -> Job:
        job = await self.create_job(
            project_id=project_id,
            job_type="full_pipeline",
            total_steps=8
        )
        
        try:
            await self._update_project_status(project_id, ProjectStatus.STORY_GENERATING)
            await self.update_job_progress(job.id, 10, "Generating story", 1)
            
            if not await self._has_scenes(project_id):
                raise Exception("No scenes found for project")
            
            await self._update_project_status(project_id, ProjectStatus.CHARACTERS_CREATING)
            await self.update_job_progress(job.id, 20, "Setting up characters", 2)
            
            characters = await self.character_service.get_project_characters(project_id)
            if not characters:
                characters = await self.character_service.setup_default_characters(project_id)
            
            await self._update_project_status(project_id, ProjectStatus.REFERENCES_GENERATING)
            await self.update_job_progress(job.id, 30, "Generating character references", 3)
            
            for char in characters:
                await self.character_service.generate_references(char.id)
                await self.character_service.train_lora(char.id)
            
            await self._update_project_status(project_id, ProjectStatus.SCENES_PROCESSING)
            await self.update_job_progress(job.id, 40, "Generating scene images", 4)
            
            await self.image_service.generate_all_scene_images(project_id)
            
            await self.update_job_progress(job.id, 50, "Generating scene videos", 5)
            
            await self.video_service.generate_all_scene_videos(project_id)
            
            await self.update_job_progress(job.id, 65, "Generating Hindi audio", 6)
            
            await self.tts_service.generate_all_audio(project_id)
            
            await self.update_job_progress(job.id, 80, "Lip-syncing videos", 7)
            
            await self.lipsync_service.sync_all_scenes(project_id)
            
            await self._update_project_status(project_id, ProjectStatus.VIDEO_ASSEMBLING)
            await self.update_job_progress(job.id, 90, "Rendering final video", 8)
            
            result = await self.render_service.render_final_video(project_id)
            
            if result.success:
                await self.complete_job(job.id, {"final_video_url": result.data})
                await self._update_project_status(project_id, ProjectStatus.COMPLETED)
            else:
                raise Exception(f"Render failed: {result.error}")
            
        except Exception as e:
            logger.error("pipeline_failed", project_id=str(project_id), error=str(e))
            await self.fail_job(job.id, str(e))
            await self._update_project_status(project_id, ProjectStatus.FAILED)
        
        return job
    
    async def _has_scenes(self, project_id: UUID) -> bool:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).limit(1)
        )
        return result.scalar_one_or_none() is not None
    
    async def _update_project_status(self, project_id: UUID, status: ProjectStatus):
        result = await self.db.execute(select(Project).where(Project.id == project_id))
        project = result.scalar_one_or_none()
        if project:
            project.status = status
            await self.db.commit()


class StepJobOrchestrator:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.story_service = StoryService(db)
        self.character_service = CharacterService(db)
        self.image_service = ImageGenerationService(db)
        self.video_service = VideoGenerationService(db)
        self.tts_service = TTSService(db)
        self.lipsync_service = LipSyncService(db)
        self.render_service = VideoRenderService(db)
    
    async def run_story_generation(self, project_id: UUID, story_concept: str) -> Job:
        job = await self.create_job(project_id, "story_generation", 1)
        try:
            await self.update_job_progress(job.id, 50, "Generating story")
            
            from ..schemas.project import StoryGenerationRequest
            request = StoryGenerationRequest(story_concept=story_concept)
            story = await self.story_service.generate_story(request)
            project = await self.story_service.create_project_from_story(story)
            
            await self.complete_job(job.id, {"project_id": str(project.id)})
        except Exception as e:
            await self.db.rollback()
            await self.fail_job(job.id, str(e))
        return job
    
    async def run_character_setup(self, project_id: UUID) -> Job:
        characters = await self.character_service.get_project_characters(project_id)
        if not characters:
            raise ValueError("Pehle character banao, phir Generate Refs dabao")
        # Fail fast with a clear message if no image provider key is configured
        self.character_service._get_image_adapter()
        job = await self.create_job(project_id, "character_setup", len(characters) * 2)
        
        try:
            step = 0
            for char in characters:
                await self.update_job_progress(job.id, step * 50 // len(characters), f"Generating references for {char.name}")
                await self.character_service.generate_references(char.id)
                step += 1
                await self.update_job_progress(job.id, step * 50 // len(characters), f"Training LoRA for {char.name}")
                await self.character_service.train_lora(char.id)
                step += 1
            
            await self.complete_job(job.id)
        except Exception as e:
            await self.db.rollback()
            await self.fail_job(job.id, str(e))
        return job
    
    async def run_scene_generation(self, project_id: UUID) -> Job:
        scenes = await self._get_scenes(project_id)
        job = await self.create_job(project_id, "scene_generation", len(scenes) * 2)
        
        try:
            step = 0
            for scene in scenes:
                await self.update_job_progress(job.id, step * 100 // (len(scenes) * 2), f"Generating image for scene {scene.scene_number}")
                await self.image_service.generate_scene_image(scene.id)
                step += 1
                await self.update_job_progress(job.id, step * 100 // (len(scenes) * 2), f"Generating video for scene {scene.scene_number}")
                await self.video_service.generate_scene_video(scene.id)
                step += 1
            
            await self.complete_job(job.id)
        except Exception as e:
            await self.db.rollback()
            await self.fail_job(job.id, str(e))
        return job
    
    async def run_audio_generation(self, project_id: UUID) -> Job:
        scenes = await self._get_scenes(project_id)
        total_dialogues = sum(len(await self._get_scene_dialogues(s.id)) for s in scenes)
        job = await self.create_job(project_id, "audio_generation", total_dialogues)
        
        try:
            step = 0
            for scene in scenes:
                dialogues = await self._get_scene_dialogues(scene.id)
                for dialogue in dialogues:
                    await self.update_job_progress(job.id, step * 100 // max(total_dialogues, 1), f"Generating audio for {dialogue.character_name}")
                    await self.tts_service.generate_dialogue_audio(dialogue.id)
                    step += 1
            
            await self.complete_job(job.id)
        except Exception as e:
            await self.db.rollback()
            await self.fail_job(job.id, str(e))
        return job
    
    async def run_lipsync(self, project_id: UUID) -> Job:
        scenes = await self._get_scenes(project_id)
        job = await self.create_job(project_id, "lipsync", len(scenes))
        
        try:
            for i, scene in enumerate(scenes):
                await self.update_job_progress(job.id, i * 100 // max(len(scenes), 1), f"Lip-syncing scene {scene.scene_number}")
                await self.lipsync_service.sync_scene(scene.id)
            
            await self.complete_job(job.id)
        except Exception as e:
            await self.db.rollback()
            await self.fail_job(job.id, str(e))
        return job
    
    async def run_final_render(self, project_id: UUID) -> Job:
        job = await self.create_job(project_id, "final_render", 1)
        try:
            await self.update_job_progress(job.id, 50, "Rendering final video")
            result = await self.render_service.render_final_video(project_id)
            if result.success:
                await self.complete_job(job.id, {"final_video_url": result.data})
            else:
                raise Exception(f"Render failed: {result.error}")
        except Exception as e:
            await self.db.rollback()
            await self.fail_job(job.id, str(e))
        return job
    
    async def create_job(self, project_id: UUID, job_type: str, total_steps: int = 0) -> Job:
        job = Job(
            project_id=project_id,
            job_type=job_type,
            status=JobStatus.PENDING,
            total_steps=total_steps,
            progress=0
        )
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)
        return job
    
    async def update_job_progress(self, job_id: UUID, progress: int, current_step: str):
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.progress = progress
            job.current_step = current_step
            job.completed_steps += 1
            await self.db.commit()
    
    async def complete_job(self, job_id: UUID, result_data: Optional[Dict] = None):
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_steps = job.total_steps
            if result_data:
                job.result_data = result_data
            await self.db.commit()
    
    async def fail_job(self, job_id: UUID, error_message: str):
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = JobStatus.FAILED
            job.error_message = error_message
            await self.db.commit()
    
    async def _get_scenes(self, project_id: UUID) -> list:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        return list(result.scalars().all())
    
    async def _get_scene_dialogues(self, scene_id: UUID) -> list:
        result = await self.db.execute(
            select(Scene).where(Scene.id == scene_id)
        )
        scene = result.scalar_one_or_none()
        if scene:
            return list(scene.dialogues)
        return []