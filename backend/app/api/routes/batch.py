from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from pydantic import BaseModel
from ....core.database import get_db
from ....services.batch_orchestrator import batch_queue_manager, BatchJob
from ....models.project import Project, Job, JobStatus
from ....schemas.project import JobResponse

router = APIRouter(prefix="/batch", tags=["batch"])


class BatchRequest(BaseModel):
    project_ids: List[UUID]
    job_type: str = "full_pipeline"
    priority: str = "normal"


@router.post("/jobs", response_model=List[JobResponse], status_code=status.HTTP_202_ACCEPTED)
async def start_batch_generation(
    request: BatchRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Generate multiple videos in batch across multiple projects"""
    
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
        batch_job = BatchJob(
            project_id=pid,
            job_type=request.job_type,
            priority=1 if request.priority == "high" else 0
        )
        await batch_queue_manager.enqueue(batch_job, request.priority)
    
    # Start workers if not running
    if not batch_queue_manager.running:
        background_tasks.add_task(batch_queue_manager.start_workers, 3)
    
    # Return placeholder jobs (actual jobs created when workers pick them up)
    return [{
        "id": pid,
        "project_id": pid,
        "job_type": request.job_type,
        "status": "queued",
        "progress": 0,
        "current_step": "Queued for batch processing",
        "completed_steps": 0,
        "total_steps": 0,
        "created_at": "2024-01-01T00:00:00"
    } for pid in request.project_ids]


@router.get("/jobs/status")
async def get_batch_status():
    """Get batch queue status"""
    return {
        "running": batch_queue_manager.running,
        "queue_sizes": {
            "high": batch_queue_manager.queues["high"].qsize(),
            "normal": batch_queue_manager.queues["normal"].qsize(),
            "low": batch_queue_manager.queues["low"].qsize()
        },
        "workers": len(batch_queue_manager.workers)
    }


@router.post("/jobs/start-workers")
async def start_batch_workers(
    num_workers: int = 3,
    background_tasks: BackgroundTasks = None
):
    """Manually start batch workers"""
    if background_tasks:
        background_tasks.add_task(batch_queue_manager.start_workers, num_workers)
    else:
        await batch_queue_manager.start_workers(num_workers)
    return {"message": f"Started {num_workers} batch workers"}


@router.post("/jobs/stop-workers")
async def stop_batch_workers():
    """Stop batch workers"""
    await batch_queue_manager.stop_workers()
    return {"message": "Batch workers stopped"}