# AI Anime Film Studio - Architecture Document

## Technology Stack

### Backend
- **Framework**: FastAPI (Python 3.11+)
- **Async**: asyncio, aiohttp for concurrent API calls
- **Task Queue**: Celery + Redis (for long-running video generation jobs)
- **Database**: PostgreSQL (production) / SQLite (development) with SQLAlchemy ORM
- **Storage**: Local filesystem (dev) / AWS S3 or Cloudflare R2 (production)
- **Authentication**: JWT tokens (optional, for multi-user)

### Frontend
- **Framework**: Streamlit (rapid dashboard development)
- **Real-time Updates**: WebSocket (via FastAPI) for job progress
- **State Management**: Streamlit session_state + backend API polling

### AI Provider Adapters (Strategy Pattern)
All external AI services accessed via adapter interfaces for easy swapping:
- `TextGenerationAdapter` - LLM for story/dialogue
- `ImageGenerationAdapter` - Anime image generation
- `VideoGenerationAdapter` - Image-to-video
- `TTSAdapter` - Hindi text-to-speech
- `LipSyncAdapter` - Audio-to-video lip synchronization
- `VideoRenderAdapter` - Final video composition

### Primary Provider Selection (Based on Research)

| Service | Primary Provider | Fallback |
|---------|-----------------|----------|
| Story/Dialogue LLM | Google Gemini Flash-Lite (free tier) | OpenAI GPT-4o / Anthropic Sonnet |
| Anime Images | Fal.ai (FLUX 3, Nano Banana Pro, Seedream 5) | Replicate (Pony Diffusion, Animagine LoRAs) |
| Image→Video | MiniMax H3 (via Fal.ai) | Fal.ai Kling v3 / Seedance 2.5 |
| Hindi TTS | ElevenLabs v4 | MiniMax speech-2.8-hd / Google Chirp 3 HD |
| Lip-Sync | Sync.so lipsync-2-pro | Wav2Lip on Fal.ai |
| Video Render | Creatomate Growth | Shotstack Pro |

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      STREAMLIT FRONTEND                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────────────┐  │
│  │ Story    │  │ Character│  │ Scene    │  │ Job Monitor    │  │
│  │ Builder  │  │ Studio   │  │ Editor   │  │ & History      │  │
│  └──────────┘  └──────────┘  └──────────┘  └────────────────┘  │
└──────────────────────────┬──────────────────────────────────────┘
                           │ REST API + WebSocket
┌──────────────────────────▼──────────────────────────────────────┐
│                      FASTAPI BACKEND                            │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  JOB ORCHESTRATOR                         │  │
│  │  (Celery Workers for async video generation pipeline)    │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐ ┌──────────┐ │
│  │ Story   │ │ Character│ │ Image    │ │ Video │ │ Audio &  │ │
│  │ Service │ │ Service  │ │ Service  │ │Service│ │ LipSync  │ │
│  └────┬────┘ └────┬─────┘ └────┬─────┘ └───┬───┘ └────┬─────┘ │
└───────┼───────────┼───────────┼───────────┼─────────┼─────────┘
        │           │           │           │         │
        ▼           ▼           ▼           ▼         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PROVIDER ADAPTER LAYER                       │
│  TextGen │ ImageGen │ VideoGen │ TTS │ LipSync │ VideoRender  │
└─────────────────────────────────────────────────────────────────┘
        │           │           │           │         │
        ▼           ▼           ▼           ▼         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      EXTERNAL AI APIs                           │
│  Gemini │ Fal.ai  │ MiniMax  │ 11Labs│ Sync.so│ Creatomate    │
│  OpenAI │ Replicate│ Kling   │ MiniMax│ Wav2Lip│ Shotstack     │
│  Anthropic│ Runway  │ Seedance│ Google│        │ JSON2Video    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Data Models

### Project
```python
class Project(BaseModel):
    id: UUID
    title: str
    genre: str
    language: str = "Hindi"
    target_duration: int = 65  # seconds
    aspect_ratio: str = "9:16"
    resolution: tuple = (1080, 1920)
    style: str = "cinematic japanese anime"
    created_at: datetime
    updated_at: datetime
```

### Character
```python
class Character(BaseModel):
    id: UUID
    project_id: UUID
    name: str
    age: int
    gender: str
    description: str  # Detailed visual description
    personality: str
    voice_profile: VoiceProfile
    reference_images: List[str]  # URLs/paths to reference images
    lora_model_id: Optional[str]  # Trained LoRA ID
    clothing: str
    consistent_features: Dict[str, str]  # hair_color, eye_color, etc.
```

### Scene
```python
class Scene(BaseModel):
    id: UUID
    project_id: UUID
    scene_number: int
    start_time: float
    end_time: float
    duration: float
    visual_description: str
    camera_direction: str
    lighting: str
    background_prompt: str
    characters: List[SceneCharacter]
    dialogues: List[Dialogue]
    image_prompt: str
    video_prompt: str
    audio_prompt: str
    lip_sync_instructions: str
    status: SceneStatus
    generated_image_url: Optional[str]
    generated_video_url: Optional[str]
    audio_url: Optional[str]
    lip_synced_video_url: Optional[str]
```

### Dialogue
```python
class Dialogue(BaseModel):
    id: UUID
    scene_id: UUID
    character_id: UUID
    character_name: str
    text_hindi: str  # Devanagari
    text_romanized: Optional[str]
    emotion: EmotionType
    start_time: float
    end_time: float
    audio_url: Optional[str]
    phoneme_timestamps: Optional[List[PhonemeTimestamp]]
```

---

## Video Generation Pipeline

### Phase 1: Pre-Production
1. **Story Input** → User provides story concept or uses sample
2. **Story Generation** → LLM creates full script with scenes, dialogues, emotions
3. **Character Creation** → Define Aira & Arjun with detailed visual specs
4. **Character Reference Generation** → Generate reference images + train LoRA
5. **Scene Breakdown** → Convert script to structured scene data

### Phase 2: Production (Per Scene, Parallelizable)
```
FOR EACH SCENE:
  1. Generate Keyframe Image
     → ImageGen(prompt + character_refs + scene_composition)
  
  2. Generate Video Clip (10s segments)
     → VideoGen(image + motion_prompt + character_refs)
     → Chain segments for >10s scenes
  
  3. Generate Hindi TTS Audio
     → TTS(dialogue_text + voice_profile + emotion)
  
  4. Lip-Sync Video
     → LipSync(video_clip + audio_track)
  
  5. Store Assets
     → Save to storage, update scene status
```

### Phase 3: Post-Production
1. **Video Assembly** → Combine all scene clips in sequence
2. **Audio Mixing** → Mix dialogue + background music + SFX
3. **Subtitles** → Burn Hindi subtitles (Devanagari)
4. **Transitions** → Add cinematic transitions between scenes
5. **Final Export** → 1080x1920 MP4, H.264, 30fps

---

## API Provider Configuration

### Environment Variables (`.env`)
```bash
# LLM Providers
GEMINI_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=

# Image/Video Generation
FAL_API_KEY=
REPLICATE_API_TOKEN=
MINIMAX_API_KEY=
RUNWAY_API_KEY=

# TTS
ELEVENLABS_API_KEY=
MINIMAX_TTS_API_KEY=
GOOGLE_CLOUD_TTS_CREDENTIALS=

# Lip-Sync
SYNC_SO_API_KEY=
WAV2LIP_FAL_ENDPOINT=

# Video Rendering
CREATOMATE_API_KEY=
SHOTSTACK_API_KEY=
JSON2VIDEO_API_KEY=

# Infrastructure
DATABASE_URL=sqlite:///./anime_studio.db
REDIS_URL=redis://localhost:6379/0
STORAGE_PATH=./storage
SECRET_KEY=your-secret-key
```

---

## Job Status Tracking

```python
class JobStatus(str, Enum):
    PENDING = "pending"
    STORY_GENERATING = "story_generating"
    CHARACTER_CREATING = "character_creating"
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
```

Progress tracked per scene and overall job with WebSocket updates to frontend.

---

## Character Consistency Strategy

### 1. Reference Images
- Generate 5-10 high-quality reference images per character (front, 3/4, profile, expressions)
- Use consistent seed + LoRA for all reference generation

### 2. LoRA Training
- Train character LoRA on reference images (Fal.ai/Replicate support)
- Use LoRA for all subsequent image/video generation

### 3. IP-Adapter + ControlNet
- IP-Adapter: Pass reference images as conditioning
- ControlNet OpenPose: Control character pose from reference
- ControlNet Depth: Maintain 3D structure

### 4. Video Generation Consistency
- MiniMax H3: Supports reference video/image/audio
- First-last frame conditioning
- Use same character reference across all scene videos

---

## Error Handling & Retry Logic

- Exponential backoff for API calls (max 3 retries)
- Circuit breaker pattern for failing providers
- Fallback to secondary provider on primary failure
- Detailed error logging with context
- User-visible error messages in dashboard

---

## Security Considerations

- API keys only in environment variables, never in code
- Backend proxies all external API calls (keys never exposed to frontend)
- JWT authentication for multi-user deployments
- Rate limiting on API endpoints
- Input validation on all user-provided data
- Secure file upload handling (if any)

---

## Deployment Architecture

### Development
- Local: FastAPI + Streamlit + SQLite + Redis (Docker Compose)
- Hot reload for development

### Production
- Backend: FastAPI on Railway/Render/Fly.io + PostgreSQL + Redis
- Frontend: Streamlit on Streamlit Cloud or same server
- Storage: Cloudflare R2 or AWS S3
- Workers: Celery on separate instances
- Monitoring: Sentry + Prometheus/Grafana

---

## Implementation Phases

### Phase 1: Foundation (Week 1)
- [ ] Project setup, config, database models
- [ ] FastAPI + Streamlit skeleton
- [ ] Provider adapter interfaces
- [ ] Basic job orchestration

### Phase 2: Story & Characters (Week 1-2)
- [ ] LLM integration for story generation
- [ ] Character creation UI
- [ ] Reference image generation + LoRA training

### Phase 3: Scene Pipeline (Week 2-3)
- [ ] Image generation per scene
- [ ] Video generation per scene
- [ ] Hindi TTS generation
- [ ] Lip-sync integration

### Phase 4: Post-Production (Week 3)
- [ ] Video assembly pipeline
- [ ] Audio mixing + background music
- [ ] Subtitle generation
- [ ] Final export

### Phase 5: Polish & Sample (Week 3-4)
- [ ] Dashboard UX improvements
- [ ] Job progress tracking
- [ ] Sample episode (Aakhri Mulaqat) end-to-end
- [ ] Documentation

---

## Sample Episode: Aakhri Mulaqat - Test Case

Used as the golden path test for the entire pipeline:
- 8 scenes, 65 seconds
- 2 characters (Aira, Arjun)
- Hindi dialogues with emotions
- Railway station + sunset setting
- Requires: consistent characters, lip-sync, emotional acting, cinematic quality

Success criteria:
- All 8 scenes generate without character drift
- Hindi lip-sync accuracy > 90%
- Final video ≥ 60 seconds
- 1080x1920 MP4 export
- Character voices distinct and emotional