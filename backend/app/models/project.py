import enum
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    String, Text, Integer, Float, ForeignKey, Enum as SQLEnum,
    JSON, DateTime, func, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from uuid import UUID
from .base import Base, UUIDMixin, TimestampMixin


class ProjectStatus(str, enum.Enum):
    DRAFT = "draft"
    STORY_GENERATING = "story_generating"
    CHARACTERS_CREATING = "characters_creating"
    REFERENCES_GENERATING = "references_generating"
    SCENES_PROCESSING = "scenes_processing"
    VIDEO_ASSEMBLING = "video_assembling"
    COMPLETED = "completed"
    FAILED = "failed"


class Project(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "projects"
    
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    genre: Mapped[str] = mapped_column(String(100), default="Romantic Drama")
    language: Mapped[str] = mapped_column(String(50), default="Hindi")
    target_duration: Mapped[int] = mapped_column(Integer, default=65)
    aspect_ratio: Mapped[str] = mapped_column(String(20), default="9:16")
    resolution_width: Mapped[int] = mapped_column(Integer, default=1080)
    resolution_height: Mapped[int] = mapped_column(Integer, default=1920)
    style: Mapped[str] = mapped_column(String(200), default="cinematic japanese anime")
    status: Mapped[ProjectStatus] = mapped_column(
        SQLEnum(ProjectStatus), default=ProjectStatus.DRAFT, nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_video_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    characters: Mapped[List["Character"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    scenes: Mapped[List["Scene"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="Scene.scene_number"
    )
    jobs: Mapped[List["Job"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("ix_projects_status_created", "status", "created_at"),
    )


class Character(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "characters"
    
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    personality: Mapped[str] = mapped_column(Text, nullable=False)
    voice_profile: Mapped[str] = mapped_column(String(100), nullable=False)
    clothing: Mapped[str] = mapped_column(String(200), nullable=False)
    consistent_features: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    reference_images: Mapped[List[str]] = mapped_column(JSON, default=list)
    lora_model_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    lora_training_status: Mapped[str] = mapped_column(String(50), default="pending")
    
    project: Mapped["Project"] = relationship(back_populates="characters")
    scene_characters: Mapped[List["SceneCharacter"]] = relationship(back_populates="character")
    dialogues: Mapped[List["Dialogue"]] = relationship(back_populates="character")
    
    __table_args__ = (
        Index("ix_characters_project", "project_id"),
    )


class SceneStatus(str, enum.Enum):
    PENDING = "pending"
    IMAGE_GENERATING = "image_generating"
    IMAGE_GENERATED = "image_generated"
    VIDEO_GENERATING = "video_generating"
    VIDEO_GENERATED = "video_generated"
    TTS_GENERATING = "tts_generating"
    TTS_GENERATED = "tts_generated"
    LIPSYNC_PROCESSING = "lipsync_processing"
    LIPSYNC_COMPLETED = "lipsync_completed"
    COMPLETED = "completed"
    FAILED = "failed"


class Scene(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "scenes"
    
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    scene_number: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    duration: Mapped[float] = mapped_column(Float, nullable=False)
    visual_description: Mapped[str] = mapped_column(Text, nullable=False)
    camera_direction: Mapped[str] = mapped_column(Text, nullable=False)
    lighting: Mapped[str] = mapped_column(Text, nullable=False)
    background_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    image_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    video_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    audio_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    lip_sync_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SceneStatus] = mapped_column(
        SQLEnum(SceneStatus), default=SceneStatus.PENDING, nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    generated_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    generated_video_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    audio_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    lip_synced_video_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    provider_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    
    project: Mapped["Project"] = relationship(back_populates="scenes")
    scene_characters: Mapped[List["SceneCharacter"]] = relationship(
        back_populates="scene", cascade="all, delete-orphan"
    )
    dialogues: Mapped[List["Dialogue"]] = relationship(
        back_populates="scene", cascade="all, delete-orphan", order_by="Dialogue.start_time"
    )
    
    __table_args__ = (
        Index("ix_scenes_project_number", "project_id", "scene_number"),
        Index("ix_scenes_status", "status"),
    )


class SceneCharacter(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "scene_characters"
    
    scene_id: Mapped[UUID] = mapped_column(ForeignKey("scenes.id"), nullable=False)
    character_id: Mapped[UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    position: Mapped[str] = mapped_column(String(50), default="center")
    action: Mapped[str] = mapped_column(Text, default="")
    expression: Mapped[str] = mapped_column(String(100), default="neutral")
    
    scene: Mapped["Scene"] = relationship(back_populates="scene_characters")
    character: Mapped["Character"] = relationship(back_populates="scene_characters")


class EmotionType(str, enum.Enum):
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    FEARFUL = "fearful"
    DISGUSTED = "disgusted"
    ROMANTIC = "romantic"
    DETERMINED = "determined"
    HOPEFUL = "hopeful"
    DESPERATE = "desperate"
    CRYING = "crying"
    SMILING_THROUGH_TEARS = "smiling_through_tears"


class Dialogue(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "dialogues"
    
    scene_id: Mapped[UUID] = mapped_column(ForeignKey("scenes.id"), nullable=False)
    character_id: Mapped[UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    character_name: Mapped[str] = mapped_column(String(100), nullable=False)
    text_hindi: Mapped[str] = mapped_column(Text, nullable=False)
    text_romanized: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    emotion: Mapped[EmotionType] = mapped_column(SQLEnum(EmotionType), default=EmotionType.NEUTRAL)
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    audio_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    phoneme_timestamps: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    tts_provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    tts_voice_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    scene: Mapped["Scene"] = relationship(back_populates="dialogues")
    character: Mapped["Character"] = relationship(back_populates="dialogues")


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    STORY_GENERATING = "story_generating"
    CHARACTERS_CREATING = "characters_creating"
    REFERENCES_GENERATING = "references_generating"
    SCENES_PROCESSING = "scenes_processing"
    SCENE_IMAGE_GEN = "scene_image_gen"
    SCENE_VIDEO_GEN = "scene_video_gen"
    SCENE_TTS_GEN = "scene_tts_gen"
    SCENE_LIPSYNC = "scene_lipsync"
    VIDEO_ASSEMBLING = "video_assembling"
    AUDIO_MIXING = "audio_mixing"
    SUBTITLES_ADDING = "subtitles_adding"
    FINAL_EXPORT = "final_export"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "jobs"
    
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    job_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        SQLEnum(JobStatus), default=JobStatus.PENDING, nullable=False
    )
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    total_steps: Mapped[int] = mapped_column(Integer, default=0)
    completed_steps: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    result_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    project: Mapped["Project"] = relationship(back_populates="jobs")
    
    __table_args__ = (
        Index("ix_jobs_project_status", "project_id", "status"),
        Index("ix_jobs_celery_task", "celery_task_id"),
    )