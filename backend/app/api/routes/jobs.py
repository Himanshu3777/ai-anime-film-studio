from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel
from ...core.database import get_db
from ...services import JobOrchestrator, StepJobOrchestrator, BatchOrchestrator, BatchJob
from ...models.project import Job, JobStatus, Project, Scene
from ...schemas.project import JobResponse

router = APIRouter(prefix="/projects/{project_id}/jobs", tags=["jobs"])


class LongVideoRequest(BaseModel):
    target_duration: int = 300  # 5 minutes default
    segment_duration: int = 10


class BatchRequest(BaseModel):
    project_ids: List[UUID]
    job_type: str = "full_pipeline"
    priority: str = "normal"


@router.get("/", response_model=List[JobResponse])
async def list_jobs(
    project_id: UUID,
    status: Optional[JobStatus] = None,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    query = select(Job).where(Job.project_id == project_id).order_by(Job.created_at.desc())
    if status:
        query = query.where(Job.status == status)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    project_id: UUID,
    job_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(
        select(Job).where(Job.id == job_id, Job.project_id == project_id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/full-pipeline", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_full_pipeline(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    orchestrator = JobOrchestrator(db)
    job = await orchestrator.run_full_pipeline(project_id)
    return job


@router.post("/story-generation", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_story_generation(
    project_id: UUID,
    story_concept: str,
    db: AsyncSession = Depends(get_db)
):
    orchestrator = StepJobOrchestrator(db)
    job = await orchestrator.run_story_generation(project_id, story_concept)
    return job


@router.post("/character-setup", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_character_setup(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    orchestrator = StepJobOrchestrator(db)
    try:
        job = await orchestrator.run_character_setup(project_id)
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(status_code=503, detail=f"Character setup failed: {e}")
    return job


@router.post("/scene-generation", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_scene_generation(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    orchestrator = StepJobOrchestrator(db)
    job = await orchestrator.run_scene_generation(project_id)
    return job


@router.post("/audio-generation", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_audio_generation(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    orchestrator = StepJobOrchestrator(db)
    job = await orchestrator.run_audio_generation(project_id)
    return job


@router.post("/lipsync", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_lipsync(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    orchestrator = StepJobOrchestrator(db)
    job = await orchestrator.run_lipsync(project_id)
    return job


@router.post("/final-render", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_final_render(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    orchestrator = StepJobOrchestrator(db)
    job = await orchestrator.run_final_render(project_id)
    return job


@router.post("/long-video", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_long_video(
    project_id: UUID,
    request: LongVideoRequest,
    db: AsyncSession = Depends(get_db)
):
    """Generate long video (5-30 minutes) with smart segmentation"""
    from sqlalchemy import select
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if request.target_duration < 60:
        raise HTTPException(status_code=400, detail="Target duration must be at least 60 seconds")
    
    if request.target_duration > 1800:
        raise HTTPException(status_code=400, detail="Target duration cannot exceed 30 minutes (1800 seconds)")
    
    batch_orchestrator = BatchOrchestrator(db)
    job = await batch_orchestrator.run_long_video_pipeline(
        project_id=project_id,
        target_duration=request.target_duration,
        segment_duration=request.segment_duration
    )
    return job


@router.post("/batch", response_model=List[JobResponse], status_code=status.HTTP_202_ACCEPTED)
async def start_batch_generation(
    request: BatchRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Generate multiple videos in batch"""
    from ...services.batch_orchestrator import batch_queue_manager, BatchJob as BatchJobModel
    
    if len(request.project_ids) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 projects per batch")
    
    # Validate all projects exist
    from sqlalchemy import select
    for pid in request.project_ids:
        result = await db.execute(select(Project).where(Project.id == pid))
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail=f"Project {pid} not found")
    
    # Enqueue batch jobs
    for pid in request.project_ids:
        batch_job = BatchJobModel(
            project_id=pid,
            job_type=request.job_type,
            priority=1 if request.priority == "high" else 0
        )
        await batch_queue_manager.enqueue(batch_job, request.priority)
    
    # Start workers if not running
    if not batch_queue_manager.running:
        background_tasks.add_task(batch_queue_manager.start_workers, 3)
    
    return [{"message": f"Batch queued for {len(request.project_ids)} projects", "status": "queued"}]


@router.get("/batch/status")
async def get_batch_status():
    """Get batch queue status"""
    from ...services.batch_orchestrator import batch_queue_manager
    return {
        "running": batch_queue_manager.running,
        "queue_sizes": {
            "high": batch_queue_manager.queues["high"].qsize(),
            "normal": batch_queue_manager.queues["normal"].qsize(),
            "low": batch_queue_manager.queues["low"].qsize()
        },
        "workers": len(batch_queue_manager.workers)
    }