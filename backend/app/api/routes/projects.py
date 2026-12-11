from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from ...core.database import get_db
from ...services import StoryService, CharacterService
from ...schemas.project import (
    ProjectCreate, ProjectUpdate, ProjectResponse, ProjectListResponse,
    CharacterCreate, CharacterUpdate, CharacterResponse,
    StoryGenerationRequest, StoryGenerationResponse
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    db: AsyncSession = Depends(get_db)
):
    from ...models.project import Project, ProjectStatus
    project = Project(
        title=project_data.title,
        description=project_data.description or "",
        genre=project_data.genre,
        language=project_data.language,
        target_duration=project_data.target_duration,
        aspect_ratio=project_data.aspect_ratio,
        resolution_width=project_data.resolution_width,
        resolution_height=project_data.resolution_height,
        style=project_data.style,
        status=ProjectStatus.DRAFT,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/", response_model=ProjectListResponse)
async def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select, func
    from ...models.project import Project
    
    total_result = await db.execute(select(func.count(Project.id)))
    total = total_result.scalar()
    
    result = await db.execute(
        select(Project).offset(skip).limit(limit).order_by(Project.created_at.desc())
    )
    projects = list(result.scalars().all())
    
    return ProjectListResponse(projects=projects, total=total)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    story_service = StoryService(db)
    project = await story_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    project_data: ProjectUpdate,
    db: AsyncSession = Depends(get_db)
):
    story_service = StoryService(db)
    project = await story_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    update_data = project_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)
    
    await db.commit()
    await db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    story_service = StoryService(db)
    project = await story_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    await db.delete(project)
    await db.commit()


@router.post("/{project_id}/generate-story", response_model=StoryGenerationResponse)
async def generate_story(
    project_id: UUID,
    request: StoryGenerationRequest,
    db: AsyncSession = Depends(get_db)
):
    story_service = StoryService(db)
    
    if project_id != UUID("00000000-0000-0000-0000-000000000000"):
        project = await story_service.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
    
    try:
        story = await story_service.generate_story(request)
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return story


@router.post("/{project_id}/create-from-story", response_model=ProjectResponse)
async def create_project_from_story(
    project_id: UUID,
    story: StoryGenerationResponse,
    db: AsyncSession = Depends(get_db)
):
    story_service = StoryService(db)
    project = await story_service.create_project_from_story(story)
    return project


@router.get("/{project_id}/characters", response_model=List[CharacterResponse])
async def get_characters(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    character_service = CharacterService(db)
    characters = await character_service.get_project_characters(project_id)
    return characters


@router.post("/{project_id}/characters", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    project_id: UUID,
    character_data: CharacterCreate,
    db: AsyncSession = Depends(get_db)
):
    from ...models.project import Character
    
    character = Character(
        project_id=project_id,
        **character_data.model_dump()
    )
    db.add(character)
    await db.commit()
    await db.refresh(character)
    return character


@router.get("/{project_id}/characters/{character_id}", response_model=CharacterResponse)
async def get_character(
    project_id: UUID,
    character_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    character_service = CharacterService(db)
    character = await character_service._get_character(character_id)
    if not character or character.project_id != project_id:
        raise HTTPException(status_code=404, detail="Character not found")
    return character


@router.patch("/{project_id}/characters/{character_id}", response_model=CharacterResponse)
async def update_character(
    project_id: UUID,
    character_id: UUID,
    character_data: CharacterUpdate,
    db: AsyncSession = Depends(get_db)
):
    character_service = CharacterService(db)
    character = await character_service._get_character(character_id)
    if not character or character.project_id != project_id:
        raise HTTPException(status_code=404, detail="Character not found")
    
    update_data = character_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(character, field, value)
    
    await db.commit()
    await db.refresh(character)
    return character