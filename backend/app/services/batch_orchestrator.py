import asyncio
import structlog
from typing import List, Dict, Any, Optional
from uuid import UUID
from dataclasses import dataclass
from enum import Enum
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from ..models.project import Project, Job, JobStatus, ProjectStatus, Scene
from ..core.config import settings
from .job import JobOrchestrator

logger = structlog.get_logger()


class BatchStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


@dataclass
class BatchJob:
    project_id: UUID
    job_type: str
    priority: int = 0
    config: Dict[str, Any] = None


class BatchOrchestrator:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.max_concurrent = settings.MAX_CONCURRENT_JOBS
        self.semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_JOBS)
        self.running_jobs: Dict[UUID, Job] = {}
        self.queue: asyncio.Queue = asyncio.Queue()
    
    async def add_to_batch(self, batch_job: BatchJob) -> Job:
        from .job import StepJobOrchestrator
        orchestrator = StepJobOrchestrator(self.db)
        
        if batch_job.job_type == "full_pipeline":
            job = await orchestrator.run_full_pipeline(batch_job.project_id)
        elif batch_job.job_type == "scene_generation":
            job = await orchestrator.run_scene_generation(batch_job.project_id)
        elif batch_job.job_type == "audio_generation":
            job = await orchestrator.run_audio_generation(batch_job.project_id)
        elif batch_job.job_type == "lipsync":
            job = await orchestrator.run_lipsync(batch_job.project_id)
        elif batch_job.job_type == "final_render":
            job = await orchestrator.run_final_render(batch_job.project_id)
        else:
            raise ValueError(f"Unknown job type: {batch_job.job_type}")
        
        return job
    
    async def process_batch(self, batch_jobs: List[BatchJob]) -> List[Job]:
        results = []
        
        async def process_single(batch_job: BatchJob):
            async with self.semaphore:
                try:
                    job = await self.add_to_batch(batch_job)
                    results.append(job)
                except Exception as e:
                    logger.error("batch_job_failed", 
                               project_id=str(batch_job.project_id),
                               error=str(e))
                    results.append(None)
        
        tasks = [process_single(bj) for bj in batch_jobs]
        await asyncio.gather(*tasks, return_exceptions=True)
        
        return [r for r in results if r is not None]
    
    async def run_long_video_pipeline(
        self,
        project_id: UUID,
        target_duration: int = 300,  # 5 minutes
        segment_duration: int = 10
    ) -> Job:
        """Extended pipeline for long videos with smart segmentation"""
        
        # Calculate segments
        num_segments = (target_duration + segment_duration - 1) // segment_duration
        
        job = await self._create_long_video_job(project_id, num_segments)
        
        try:
            # Phase 1: Story with extended structure
            await self._update_job(job.id, 10, "Generating extended story")
            await self._generate_long_story(project_id, target_duration)
            
            # Phase 2: Characters (once)
            await self._update_job(job.id, 20, "Setting up characters")
            await self._setup_characters(project_id)
            
            # Phase 3: Process segments in parallel batches
            await self._update_job(job.id, 30, "Generating scene segments")
            
            segments = await self._get_segments(project_id)
            batch_size = min(settings.SCENE_PARALLELISM, self.max_concurrent)
            
            for i in range(0, len(segments), batch_size):
                batch = segments[i:i+batch_size]
                await self._process_segment_batch(project_id, batch, job, i, len(segments))
            
            # Phase 4: Stitch segments with crossfades
            await self._update_job(job.id, 85, "Stitching segments")
            final_url = await self._stitch_segments(project_id, segments)
            
            # Phase 5: Final render with transitions
            await self._update_job(job.id, 95, "Final render with transitions")
            await self._final_render_long(project_id, final_url, job)
            
            await self._complete_job(job.id, {"final_video_url": final_url})
            
        except Exception as e:
            logger.error("long_video_failed", project_id=str(project_id), error=str(e))
            await self._fail_job(job.id, str(e))
        
        return job
    
    async def _process_segment_batch(
        self,
        project_id: UUID,
        segments: List[Scene],
        parent_job: Job,
        batch_index: int,
        total_batches: int
    ):
        """Process a batch of segments in parallel"""
        
        async def process_segment(scene: Scene):
            # Image → Video → Audio → LipSync for each scene
            await self._generate_scene_image(scene.id)
            await self._generate_scene_video(scene.id)
            await self._generate_scene_audio(scene.id)
            await self._sync_scene(scene.id)
        
        tasks = [process_segment(s) for s in segments]
        await asyncio.gather(*tasks, return_exceptions=True)
        
        progress = 30 + int((batch_index + 1) / total_batches * 50)
        await self._update_job(parent_job.id, progress, f"Completed batch {batch_index + 1}/{total_batches}")
    
    async def _stitch_segments(self, project_id: UUID, segments: List[Scene]) -> str:
        """Use render provider to stitch with crossfades"""
        from .render import VideoRenderService
        render_service = VideoRenderService(self.db)
        
        # Build timeline with crossfade transitions
        scene_data = []
        for i, scene in enumerate(segments):
            video_url = scene.lip_synced_video_url or scene.generated_video_url
            if video_url:
                scene_data.append({
                    "scene_number": scene.scene_number,
                    "duration": scene.duration,
                    "video_url": video_url.replace("file://", ""),
                    "transition": "crossfade" if i > 0 else "none",
                    "transition_duration": 0.5
                })
        
        result = await render_service._get_render_adapter().render(
            scenes=scene_data,
            output_settings={
                "width": 1080,
                "height": 1920,
                "fps": 30,
                "transitions": True
            }
        )
        
        return result.data if result.success else None
    
    async def _create_long_video_job(self, project_id: UUID, num_segments: int) -> Job:
        job = Job(
            project_id=project_id,
            job_type="long_video_pipeline",
            status=JobStatus.PENDING,
            total_steps=num_segments + 5,
            progress=0
        )
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)
        return job
    
    async def _update_job(self, job_id: UUID, progress: int, step: str):
        await self.db.execute(
            update(Job).where(Job.id == job_id).values(
                progress=progress,
                current_step=step,
                completed_steps=Job.completed_steps + 1
            )
        )
        await self.db.commit()
    
    async def _complete_job(self, job_id: UUID, result: Dict):
        await self.db.execute(
            update(Job).where(Job.id == job_id).values(
                status=JobStatus.COMPLETED,
                progress=100,
                result_data=result
            )
        )
        await self.db.commit()
    
    async def _fail_job(self, job_id: UUID, error: str):
        await self.db.execute(
            update(Job).where(Job.id == job_id).values(
                status=JobStatus.FAILED,
                error_message=error
            )
        )
        await self.db.commit()
    
    async def _generate_long_story(self, project_id: UUID, target_duration: int):
        # Long story generation is not wired yet. Fail loudly if the
        # project has no scenes, instead of silently producing an
        # empty video. Create scenes first via /generate-story.
        segments = await self._get_segments(project_id)
        if not segments:
            raise ValueError(
                "Long video needs existing scenes. Generate a story first "
                "via POST /projects/{id}/generate-story, then run long-video."
            )
        logger.info("long_story_existing_scenes", project_id=str(project_id), scenes=len(segments))
    
    async def _setup_characters(self, project_id: UUID):
        from .character import CharacterService
        service = CharacterService(self.db)
        characters = await service.get_project_characters(project_id)
        for char in characters:
            await service.generate_references(char.id)
            await service.train_lora(char.id)
    
    async def _get_segments(self, project_id: UUID) -> List[Scene]:
        result = await self.db.execute(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
        )
        return list(result.scalars().all())
    
    async def _generate_scene_image(self, scene_id: UUID):
        from .image import ImageGenerationService
        service = ImageGenerationService(self.db)
        await service.generate_scene_image(scene_id)
    
    async def _generate_scene_video(self, scene_id: UUID):
        from .video import VideoGenerationService
        service = VideoGenerationService(self.db)
        await service.generate_scene_video(scene_id)
    
    async def _generate_scene_audio(self, scene_id: UUID):
        from .tts import TTSService
        service = TTSService(self.db)
        await service.generate_scene_audio(scene_id)
    
    async def _sync_scene(self, scene_id: UUID):
        from .lipsync import LipSyncService
        service = LipSyncService(self.db)
        await service.sync_scene(scene_id)
    
    async def _final_render_long(self, project_id: UUID, video_url: str, job: Job):
        # Update project with final video
        await self.db.execute(
            update(Project).where(Project.id == project_id).values(
                final_video_url=video_url,
                status=ProjectStatus.COMPLETED
            )
        )
        await self.db.commit()


class BatchQueueManager:
    """Manages multiple video generation queues"""
    
    def __init__(self):
        self.queues: Dict[str, asyncio.Queue] = {
            "high": asyncio.Queue(),
            "normal": asyncio.Queue(),
            "low": asyncio.Queue()
        }
        self.workers: List[asyncio.Task] = []
        self.running = False
    
    async def start_workers(self, num_workers: int = 3):
        self.running = True
        for i in range(num_workers):
            task = asyncio.create_task(self._worker(f"worker-{i}"))
            self.workers.append(task)
    
    async def stop_workers(self):
        self.running = False
        for task in self.workers:
            task.cancel()
        await asyncio.gather(*self.workers, return_exceptions=True)
    
    async def enqueue(self, batch_job: BatchJob, priority: str = "normal"):
        await self.queues[priority].put(batch_job)
    
    async def _worker(self, name: str):
        while self.running:
            try:
                # Check high priority first
                batch_job = None
                for priority in ["high", "normal", "low"]:
                    if not self.queues[priority].empty():
                        batch_job = await self.queues[priority].get()
                        break
                
                if batch_job is None:
                    await asyncio.sleep(1)
                    continue
                
                # Process job
                logger.info("batch_worker_processing", worker=name, project_id=str(batch_job.project_id))
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("batch_worker_error", worker=name, error=str(e))
                await asyncio.sleep(5)


# Global batch queue manager
batch_queue_manager = BatchQueueManager()