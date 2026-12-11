from functools import lru_cache
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    APP_NAME: str = "AI Anime Film Studio"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    SECRET_KEY: str = Field(default="dev-secret-change-in-production-please-32", min_length=32)
    CORS_ORIGINS: str = "http://localhost:8501,http://127.0.0.1:8501"
    APP_API_KEY: Optional[str] = None  # if set, API requires X-API-Key header
    
    DATABASE_URL: str = "sqlite+aiosqlite:///./anime_studio.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    
    STORAGE_PATH: str = "./storage"
    TEMP_PATH: str = "./storage/temp"
    OUTPUT_PATH: str = "./storage/output"
    REFERENCE_PATH: str = "./storage/references"
    
    # LLM Providers
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    NVIDIA_API_KEY: Optional[str] = None
    NVIDIA_MODEL: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    
    # Image/Video Generation
    FAL_API_KEY: Optional[str] = None
    REPLICATE_API_TOKEN: Optional[str] = None
    MINIMAX_API_KEY: Optional[str] = None
    RUNWAY_API_KEY: Optional[str] = None
    
    # TTS Providers
    ELEVENLABS_API_KEY: Optional[str] = None
    MINIMAX_TTS_API_KEY: Optional[str] = None
    GOOGLE_CLOUD_TTS_CREDENTIALS: Optional[str] = None
    
    # Lip-Sync Providers
    SYNC_SO_API_KEY: Optional[str] = None
    WAV2LIP_FAL_ENDPOINT: Optional[str] = None
    
    # Video Rendering
    CREATOMATE_API_KEY: Optional[str] = None
    SHOTSTACK_API_KEY: Optional[str] = None
    JSON2VIDEO_API_KEY: Optional[str] = None
    CREATOMATE_TEMPLATE_ID: Optional[str] = None
    
    # Minimax Group ID for TTS
    MINIMAX_GROUP_ID: Optional[str] = None
    
    # Default Providers (Primary)
    DEFAULT_LLM_PROVIDER: str = "gemini"
    DEFAULT_IMAGE_PROVIDER: str = "fal"
    DEFAULT_VIDEO_PROVIDER: str = "minimax"
    DEFAULT_TTS_PROVIDER: str = "elevenlabs"
    DEFAULT_LIPSYNC_PROVIDER: str = "sync"
    DEFAULT_RENDER_PROVIDER: str = "creatomate"
    
    # Video Settings
    TARGET_RESOLUTION: tuple = (1080, 1920)
    TARGET_FPS: int = 30
    TARGET_DURATION: int = 65
    MIN_DURATION: int = 60
    ASPECT_RATIO: str = "9:16"
    VIDEO_CODEC: str = "libx264"
    AUDIO_CODEC: str = "aac"
    
    # Image Generation
    DEFAULT_NEGATIVE_PROMPT: str = "blurry, low quality, distorted, ugly, deformed, extra limbs, bad anatomy, watermark, text, signature, ugly eyes, crossed eyes, mutated hands, extra fingers, missing fingers, fused fingers, too many fingers, bad hands, poorly drawn face, poorly drawn hands, mutation, deformed, ugly, bad proportions, gross proportions, malformed limbs, missing arms, missing legs, extra arms, extra legs, fused limbs, too many limbs, disfigured, deformed face, bad face, ugly face, cloned face, double head, extra head, malformed head, missing head"
    
    # Character Defaults
    DEFAULT_CHARACTERS: List[dict] = [
        {
            "name": "Aira",
            "age": 21,
            "gender": "female",
            "description": "Beautiful 21-year-old anime girl with long silky black hair, large expressive brown eyes, elegant facial features, modern fashionable clothing, soft emotional Hindi-speaking voice",
            "personality": "Gentle, emotional, expressive, deeply loving",
            "voice_profile": "young_adult_female_hindi_soft_emotional",
            "clothing": "Modern fashionable outfit, elegant style",
            "consistent_features": {
                "hair_color": "black",
                "hair_style": "long_silky",
                "eye_color": "brown",
                "eye_shape": "large_expressive"
            }
        },
        {
            "name": "Arjun",
            "age": 23,
            "gender": "male",
            "description": "Handsome 23-year-old anime boy with black slightly messy hair, deep brown eyes, casual modern clothing, warm emotional Hindi-speaking voice",
            "personality": "Warm, determined, emotionally expressive, deeply loving",
            "voice_profile": "young_adult_male_hindi_warm_emotional",
            "clothing": "Casual modern outfit, relaxed style",
            "consistent_features": {
                "hair_color": "black",
                "hair_style": "slightly_messy",
                "eye_color": "deep_brown",
                "eye_shape": "deep_expressive"
            }
        }
    ]
    
    # Job Settings
    MAX_CONCURRENT_JOBS: int = 3
    JOB_TIMEOUT_SECONDS: int = 3600
    SCENE_PARALLELISM: int = 2
    
    # Retry Settings
    MAX_RETRIES: int = 3
    RETRY_BASE_DELAY: float = 2.0
    RETRY_MAX_DELAY: float = 60.0
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()