# AI Anime Film Studio

A professional AI-powered anime video creation studio that generates cinematic anime films with Hindi-speaking characters, accurate lip-sync, consistent character appearances, and expressive facial animation.

## Features

- **Story Generation**: AI-powered story and dialogue generation in Hindi (Devanagari)
- **Character Consistency**: LoRA training, IP-Adapter, ControlNet for consistent characters across scenes
- **Anime Image Generation**: High-quality anime images via Fal.ai (FLUX, Nano Banana, Seedream) or Replicate
- **Image-to-Video**: Cinematic animation via MiniMax H3, Kling, Seedance with character references
- **Hindi TTS**: Natural emotional voices via ElevenLabs v4, MiniMax, or Google Chirp 3 HD
- **Lip-Sync**: Accurate Hindi phoneme alignment via Sync.so (4K) or Wav2Lip
- **Video Rendering**: Professional composition via Creatomate, Shotstack, or JSON2Video
- **Job Orchestration**: Async pipeline with Celery + Redis, progress tracking
- **Dashboard**: Streamlit-based UI for project management

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Streamlit  │────▶│   FastAPI   │────▶│   Celery    │
│  Frontend   │     │   Backend   │     │   Workers   │
└─────────────┘     └─────────────┘     └─────────────┘
                           │                    │
                    ┌──────┴──────┐       ┌─────┴─────┐
                    │  Provider   │       │  Provider │
                    │  Adapters   │       │  Adapters │
                    └─────────────┘       └───────────┘
                           │                    │
                    ┌──────┴──────┐       ┌─────┴─────┐
                    │  External   │       │  External │
                    │    APIs     │       │    APIs   │
                    └─────────────┘       └───────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose (recommended)
- API keys for at least one provider in each category

### 1. Clone and Configure

```bash
cd "D:\Video gererate"
cp .env.example .env
# Edit .env with your API keys
```

### 2. Required API Keys (Minimum)

At minimum, you need **one provider per category**:

| Category | Recommended (Free Tier) | Premium Options |
|----------|------------------------|-----------------|
| **LLM** | Google Gemini (1.5M tokens/day free) | OpenAI GPT-4o, Anthropic Sonnet |
| **Images** | Fal.ai (pay-per-use) | Replicate (pay-per-use) |
| **Video** | Fal.ai MiniMax H3 / Seedance | Kling, Runway |
| **TTS** | ElevenLabs (10K chars/mo free) | MiniMax, Google Cloud |
| **Lip-Sync** | Sync.so ($5/mo hobbyist) | Wav2Lip on Fal.ai |
| **Render** | Creatomate ($45/mo) | Shotstack, JSON2Video |

### 3. Run with Docker (Recommended)

```bash
docker-compose up -d --build
```

Access:
- **Frontend**: http://localhost:8501
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### 4. Run Locally (Development)

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp ../.env .
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend
pip install -r requirements.txt
streamlit run app.py

# Worker (new terminal)
cd backend
celery -A app.tasks.celery_app worker --loglevel=info
```

## Sample Episode: Aakhri Mulaqat

The studio includes a complete sample episode "Aakhri Mulaqat - The Last Promise":

- **Duration**: 65 seconds
- **Scenes**: 8
- **Characters**: Aira (21F) & Arjun (23M)
- **Language**: Hindi (Devanagari)
- **Style**: Cinematic Japanese Anime
- **Export**: 1080x1920 MP4, Instagram Reels ready

To generate:
1. Create a new project
2. Click "Load Sample Episode" in sidebar
3. Go to Job Monitor → "Full Pipeline"
4. Wait for completion (~10-20 minutes depending on providers)

## Project Structure

```
D:\Video gererate\
├── backend/
│   ├── app/
│   │   ├── api/routes/        # FastAPI routes
│   │   ├── adapters/          # Provider adapters (Strategy pattern)
│   │   ├── core/              # Config, database
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Business logic services
│   │   ├── tasks/             # Celery tasks
│   │   └── main.py            # FastAPI app
│   ├── requirements.txt
│   ├── Dockerfile
│   └── Dockerfile.worker
├── frontend/
│   ├── app.py                 # Streamlit dashboard
│   ├── requirements.txt
│   └── Dockerfile
├── storage/                   # Generated assets
├── docker-compose.yml
├── .env.example
├── ARCHITECTURE.md
└── README.md
```

## Provider Setup Guide

### Google Gemini (Free Tier - Recommended for LLM)
1. Go to [Google AI Studio](https://aistudio.google.com/)
2. Create API key
3. Add to `.env`: `GEMINI_API_KEY=your_key`

### Fal.ai (Recommended for Images/Video/Lip-Sync)
1. Sign up at [fal.ai](https://fal.ai/)
2. Get API key from dashboard
3. Add to `.env`: `FAL_API_KEY=your_key`

### ElevenLabs (Best Hindi TTS)
1. Sign up at [elevenlabs.io](https://elevenlabs.io/)
2. Get API key from profile
3. Add to `.env`: `ELEVENLABS_API_KEY=your_key`

### Sync.so (Best Lip-Sync)
1. Sign up at [sync.so](https://sync.so/)
2. Get API key
3. Add to `.env`: `SYNC_SO_API_KEY=your_key`

### Creatomate (Video Rendering)
1. Sign up at [creatomate.com](https://creatomate.com/)
2. Get API key
3. Add to `.env`: `CREATOMATE_API_KEY=your_key`

## API Endpoints

### Projects
- `POST /projects/` - Create project
- `GET /projects/` - List projects
- `GET /projects/{id}` - Get project
- `PATCH /projects/{id}` - Update project
- `DELETE /projects/{id}` - Delete project
- `POST /projects/{id}/generate-story` - Generate story
- `POST /projects/{id}/create-from-story` - Create project from story

### Characters
- `GET /projects/{id}/characters` - List characters
- `POST /projects/{id}/characters` - Create character
- `GET /projects/{id}/characters/{char_id}` - Get character
- `PATCH /projects/{id}/characters/{char_id}` - Update character

### Scenes
- `GET /projects/{id}/scenes/` - List scenes
- `POST /projects/{id}/scenes/` - Create scene
- `GET /projects/{id}/scenes/{scene_id}` - Get scene
- `PATCH /projects/{id}/scenes/{scene_id}` - Update scene

### Jobs
- `GET /projects/{id}/jobs/` - List jobs
- `POST /projects/{id}/jobs/full-pipeline` - Start full pipeline
- `POST /projects/{id}/jobs/story-generation` - Generate story
- `POST /projects/{id}/jobs/character-setup` - Setup characters
- `POST /projects/{id}/jobs/scene-generation` - Generate scenes
- `POST /projects/{id}/jobs/audio-generation` - Generate audio
- `POST /projects/{id}/jobs/lipsync` - Lip-sync videos
- `POST /projects/{id}/jobs/final-render` - Render final video

### Providers
- `GET /providers/status` - Check all provider health
- `GET /providers/tts/voices` - List TTS voices

## Cost Estimation (Monthly Production: 10 episodes × 3 min)

| Component | Primary Cost | Budget Cost |
|-----------|-------------|-------------|
| LLM (Story) | $2.50 (Gemini Flash-Lite) | $0 (Free tier) |
| Images (300 keyframes) | $12 (Fal.ai) | $8 (Replicate) |
| Video (30 min) | $150 (MiniMax H3) | $90 (Seedance) |
| TTS (30 min) | $18 (ElevenLabs) | $10 (MiniMax) |
| Lip-Sync (30 min) | $150 (Sync.so) | $36 (Wav2Lip) |
| Render (30 min) | $108 (Creatomate) | $39 (Shotstack) |
| **Total** | **~$440/mo** | **~$183/mo** |

## Development Roadmap

- [x] Phase 1: Foundation (FastAPI, Streamlit, DB, Adapters)
- [x] Phase 2: Story & Characters (LLM, Character Refs, LoRA)
- [x] Phase 3: Scene Pipeline (Images, Video, TTS, Lip-Sync)
- [x] Phase 4: Post-Production (Render, Audio Mix, Subtitles)
- [ ] Phase 5: Polish (UI, Sample Episode, Docs)

## License

MIT License - Feel free to use for commercial projects.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

For issues and feature requests, please use the GitHub issue tracker.