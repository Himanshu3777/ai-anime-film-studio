from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from .....core.database import get_db
from .....models.project import Scene, SceneStatus, Dialogue, EmotionType
from .....schemas.project import (
    SceneCreate, SceneUpdate, SceneResponse,
    DialogueCreate, DialogueUpdate, DialogueResponse,
    SceneCharacterCreate, SceneCharacterResponse
)

router = APIRouter(prefix="/projects/{project_id}/scenes", tags=["scenes"])


@router.get("/", response_model=List[SceneResponse])
async def list_scenes(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(
        select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_number)
    )
    return list(result.scalars().all())


@router.post("/", response_model=SceneResponse, status_code=status.HTTP_201_CREATED)
async def create_scene(
    project_id: UUID,
    scene_data: SceneCreate,
    db: AsyncSession = Depends(get_db)
):
    from .....models.project import Scene, SceneCharacter, Dialogue
    
    scene = Scene(
        project_id=project_id,
        scene_number=scene_data.scene_number,
        start_time=scene_data.start_time,
        end_time=scene_data.end_time,
        duration=scene_data.duration,
        visual_description=scene_data.visual_description,
        camera_direction=scene_data.camera_direction,
        lighting=scene_data.lighting,
        background_prompt=scene_data.background_prompt,
        image_prompt=scene_data.image_prompt,
        video_prompt=scene_data.video_prompt,
        audio_prompt=scene_data.audio_prompt,
        lip_sync_instructions=scene_data.lip_sync_instructions
    )
    db.add(scene)
    await db.flush()
    
    for sc_char in scene_data.characters:
        scene_char = SceneCharacter(
            scene_id=scene.id,
            **sc_char.model_dump()
        )
        db.add(scene_char)
    
    for dialogue in scene_data.dialogues:
        dlg = Dialogue(
            scene_id=scene.id,
            **dialogue.model_dump()
        )
        db.add(dlg)
    
    await db.commit()
    await db.refresh(scene)
    return scene


@router.get("/{scene_id}", response_model=SceneResponse)
async def get_scene(
    project_id: UUID,
    scene_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(
        select(Scene).where(Scene.id == scene_id, Scene.project_id == project_id)
    )
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene


@router.patch("/{scene_id}", response_model=SceneResponse)
async def update_scene(
    project_id: UUID,
    scene_id: UUID,
    scene_data: SceneUpdate,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    from .....models.project import SceneCharacter, Dialogue
    
    result = await db.execute(
        select(Scene).where(Scene.id == scene_id, Scene.project_id == project_id)
    )
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    
    update_data = scene_data.model_dump(exclude_unset=True, exclude={"characters", "dialogues"})
    for field, value in update_data.items():
        setattr(scene, field, value)
    
    if scene_data.characters is not None:
        await db.execute(
            SceneCharacter.__table__.delete().where(SceneCharacter.scene_id == scene_id)
        )
        for sc_char in scene_data.characters:
            scene_char = SceneCharacter(scene_id=scene_id, **sc_char.model_dump())
            db.add(scene_char)
    
    if scene_data.dialogues is not None:
        await db.execute(
            Dialogue.__table__.delete().where(Dialogue.scene_id == scene_id)
        )
        for dialogue in scene_data.dialogues:
            dlg = Dialogue(scene_id=scene_id, **dialogue.model_dump())
            db.add(dlg)
    
    await db.commit()
    await db.refresh(scene)
    return scene


@router.delete("/{scene_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scene(
    project_id: UUID,
    scene_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(
        select(Scene).where(Scene.id == scene_id, Scene.project_id == project_id)
    )
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    
    await db.delete(scene)
    await db.commit()


@router.get("/{scene_id}/dialogues", response_model=List[DialogueResponse])
async def get_scene_dialogues(
    project_id: UUID,
    scene_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(
        select(Dialogue).where(Dialogue.scene_id == scene_id).order_by(Dialogue.start_time)
    )
    return list(result.scalars().all())


@router.post("/{scene_id}/dialogues", response_model=DialogueResponse, status_code=status.HTTP_201_CREATED)
async def create_dialogue(
    project_id: UUID,
    scene_id: UUID,
    dialogue_data: DialogueCreate,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    from .....models.project import Scene, Dialogue
    
    result = await db.execute(
        select(Scene).where(Scene.id == scene_id, Scene.project_id == project_id)
    )
    scene = result.scalar_one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    
    dialogue = Dialogue(scene_id=scene_id, **dialogue_data.model_dump())
    db.add(dialogue)
    await db.commit()
    await db.refresh(dialogue)
    return dialogue


@router.patch("/{scene_id}/dialogues/{dialogue_id}", response_model=DialogueResponse)
async def update_dialogue(
    project_id: UUID,
    scene_id: UUID,
    dialogue_id: UUID,
    dialogue_data: DialogueUpdate,
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    result = await db.execute(
        select(Dialogue).where(Dialogue.id == dialogue_id, Dialogue.scene_id == scene_id)
    )
    dialogue = result.scalar_one_or_none()
    if not dialogue:
        raise HTTPException(status_code=404, detail="Dialogue not found")
    
    update_data = dialogue_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(dialogue, field, value)
    
    await db.commit()
    await db.refresh(dialogue)
    return dialogue