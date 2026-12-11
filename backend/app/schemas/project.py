from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, model_validator, field_validator
from uuid import UUID
from ..models.project import ProjectStatus, SceneStatus, JobStatus, EmotionType


class ProjectBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    genre: str = "Romantic Drama"
    language: str = "Hindi"
    target_duration: int = Field(default=65, ge=60, le=1800)
    aspect_ratio: str = "9:16"
    resolution_width: int = 1080
    resolution_height: int = 1920
    style: str = "cinematic japanese anime"


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    genre: Optional[str] = None
    target_duration: Optional[int] = Field(None, ge=60, le=1800)
    status: Optional[ProjectStatus] = None


class ProjectResponse(ProjectBase):
    id: UUID
    status: ProjectStatus
    error_message: Optional[str] = None
    final_video_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class ProjectListResponse(BaseModel):
    projects: List[ProjectResponse]
    total: int


class CharacterBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=18, le=100)
    gender: str = Field(..., pattern="^(male|female|other)$")
    description: str
    personality: str
    voice_profile: str
    clothing: str
    consistent_features: Dict[str, Any] = Field(default_factory=dict)


class CharacterCreate(CharacterBase):
    pass


class CharacterUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    age: Optional[int] = Field(None, ge=18, le=100)
    description: Optional[str] = None
    personality: Optional[str] = None
    voice_profile: Optional[str] = None
    clothing: Optional[str] = None
    consistent_features: Optional[Dict[str, Any]] = None


class CharacterResponse(CharacterBase):
    id: UUID
    project_id: UUID
    reference_images: List[str] = Field(default_factory=list)
    lora_model_id: Optional[str] = None
    lora_training_status: str = "pending"
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class SceneCharacterBase(BaseModel):
    character_id: Optional[UUID] = None
    character_name: Optional[str] = None
    position: str = "center"
    action: str = ""
    expression: str = "neutral"


class SceneCharacterCreate(SceneCharacterBase):
    pass


class SceneCharacterResponse(SceneCharacterBase):
    id: UUID
    scene_id: UUID
    character: Optional[CharacterResponse] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


_EMOTION_ALIASES = {
    "love": "romantic", "sadness": "sad", "joy": "happy", "anger": "angry",
    "fear": "fearful", "surprise": "surprised", "hope": "hopeful",
    "desperation": "desperate", "determination": "determined",
    "happiness": "happy", "romance": "romantic",
}

class DialogueBase(BaseModel):
    character_id: Optional[UUID] = None
    character_name: str
    text_hindi: str
    text_romanized: Optional[str] = None
    emotion: EmotionType = EmotionType.NEUTRAL

    @field_validator("emotion", mode="before")
    @classmethod
    def _map_emotion_alias(cls, v):
        if isinstance(v, str):
            return _EMOTION_ALIASES.get(v.strip().lower(), v.strip().lower())
        return v
    start_time: float = Field(..., ge=0)
    end_time: float = Field(..., ge=0)


class DialogueCreate(DialogueBase):
    @model_validator(mode="after")
    def _check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time")
        return self


class DialogueUpdate(BaseModel):
    text_hindi: Optional[str] = None
    text_romanized: Optional[str] = None
    emotion: Optional[EmotionType] = None
    start_time: Optional[float] = Field(None, ge=0)
    end_time: Optional[float] = Field(None, ge=0)


class DialogueResponse(DialogueBase):
    id: UUID
    scene_id: UUID
    audio_url: Optional[str] = None
    phoneme_timestamps: Optional[List[Dict[str, Any]]] = None
    tts_provider: Optional[str] = None
    tts_voice_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class SceneBase(BaseModel):
    scene_number: int = Field(..., ge=1)
    start_time: float = Field(..., ge=0)
    end_time: float = Field(..., ge=0)
    duration: float = Field(..., gt=0)
    visual_description: str
    camera_direction: str
    lighting: str
    background_prompt: str
    image_prompt: str
    video_prompt: str
    audio_prompt: str
    lip_sync_instructions: str


class SceneCreate(SceneBase):
    characters: List[SceneCharacterCreate] = Field(default_factory=list)
    dialogues: List[DialogueCreate] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time")
        return self


class SceneUpdate(BaseModel):
    visual_description: Optional[str] = None
    camera_direction: Optional[str] = None
    lighting: Optional[str] = None
    background_prompt: Optional[str] = None
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    audio_prompt: Optional[str] = None
    lip_sync_instructions: Optional[str] = None
    status: Optional[SceneStatus] = None
    characters: Optional[List[SceneCharacterCreate]] = None
    dialogues: Optional[List[DialogueCreate]] = None


class SceneResponse(SceneBase):
    id: UUID
    project_id: UUID
    status: SceneStatus
    error_message: Optional[str] = None
    generated_image_url: Optional[str] = None
    generated_video_url: Optional[str] = None
    audio_url: Optional[str] = None
    lip_synced_video_url: Optional[str] = None
    provider_metadata: Dict[str, Any] = Field(default_factory=dict)
    characters: List[SceneCharacterResponse] = Field(default_factory=list)
    dialogues: List[DialogueResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class JobBase(BaseModel):
    job_type: str
    total_steps: int = 0


class JobCreate(JobBase):
    pass


class JobResponse(JobBase):
    id: UUID
    project_id: UUID
    status: JobStatus
    progress: int
    current_step: Optional[str] = None
    completed_steps: int
    error_message: Optional[str] = None
    result_data: Optional[Dict[str, Any]] = None
    celery_task_id: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class StoryGenerationRequest(BaseModel):
    story_concept: str
    genre: str = "Romantic Drama"
    target_duration: int = Field(default=65, ge=60, le=1800)
    characters: List[CharacterCreate] = Field(default_factory=list)
    style: str = "cinematic japanese anime"
    language: str = "Hindi"


class StoryGenerationResponse(BaseModel):
    project_id: UUID
    title: str
    description: str
    scenes: List[SceneCreate]
    characters: List[CharacterCreate]
    estimated_duration: float