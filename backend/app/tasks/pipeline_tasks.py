from celery import shared_task
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from uuid import UUID
import asyncio
import structlog
from ..core.config import settings
from ..core.database import Base
from ..services import JobOrchestrator

logger = structlog.get_logger()

engine = create_async_engine(settings.DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


@shared_task(bind=True, max_retries=3)
def run_full_pipeline_task(self, project_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            orchestrator = JobOrchestrator(db)
            job = await orchestrator.run_full_pipeline(UUID(project_id))
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("pipeline_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def run_story_generation_task(self, project_id: str, story_concept: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            from ..services import StepJobOrchestrator
            orchestrator = StepJobOrchestrator(db)
            job = await orchestrator.run_story_generation(UUID(project_id), story_concept)
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("story_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=30)


@shared_task(bind=True, max_retries=3)
def run_character_setup_task(self, project_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            from ..services import StepJobOrchestrator
            orchestrator = StepJobOrchestrator(db)
            job = await orchestrator.run_character_setup(UUID(project_id))
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("character_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=30)


@shared_task(bind=True, max_retries=3)
def run_scene_generation_task(self, project_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            from ..services import StepJobOrchestrator
            orchestrator = StepJobOrchestrator(db)
            job = await orchestrator.run_scene_generation(UUID(project_id))
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("scene_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def run_audio_generation_task(self, project_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            from ..services import StepJobOrchestrator
            orchestrator = StepJobOrchestrator(db)
            job = await orchestrator.run_audio_generation(UUID(project_id))
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("audio_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=30)


@shared_task(bind=True, max_retries=3)
def run_lipsync_task(self, project_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            from ..services import StepJobOrchestrator
            orchestrator = StepJobOrchestrator(db)
            job = await orchestrator.run_lipsync(UUID(project_id))
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("lipsync_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def run_final_render_task(self, project_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            from ..services import StepJobOrchestrator
            orchestrator = StepJobOrchestrator(db)
            job = await orchestrator.run_final_render(UUID(project_id))
            return {"job_id": str(job.id), "status": job.status.value}
    
    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error("render_task_failed", project_id=project_id, error=str(exc))
        raise self.retry(exc=exc, countdown=60)