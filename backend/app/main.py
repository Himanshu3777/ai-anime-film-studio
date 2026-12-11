from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import structlog
from .core.config import settings
from .core.database import init_db, close_db
from .api.routes import projects, scenes, jobs, providers, batch
from .adapters import provider_registry
from .adapters.llm import GeminiAdapter, OpenAIAdapter, AnthropicAdapter, NvidiaAdapter
from .adapters.image import FalImageAdapter, ReplicateImageAdapter
from .adapters.video import FalVideoAdapter, KlingVideoAdapter, SeedanceVideoAdapter, ReplicateVideoAdapter
from .adapters.tts import ElevenLabsAdapter, MiniMaxTTSAdapter, GoogleTTSAdapter
from .adapters.lipsync import SyncSoAdapter, Wav2LipFalAdapter
from .adapters.render import CreatomateAdapter, ShotstackAdapter


structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    
    if settings.GEMINI_API_KEY:
        provider_registry.register_text_generator("gemini", GeminiAdapter(settings.GEMINI_API_KEY))
        provider_registry.register_text_generator("gemini-flash", GeminiAdapter(settings.GEMINI_API_KEY, "gemini-2.0-flash"))
        provider_registry.register_text_generator("gemini-flash-lite", GeminiAdapter(settings.GEMINI_API_KEY, "gemini-2.0-flash-lite"))
    
    if settings.OPENAI_API_KEY:
        provider_registry.register_text_generator("openai", OpenAIAdapter(settings.OPENAI_API_KEY))
        provider_registry.register_text_generator("openai-gpt4o", OpenAIAdapter(settings.OPENAI_API_KEY, "gpt-4o"))
        provider_registry.register_text_generator("openai-gpt4o-mini", OpenAIAdapter(settings.OPENAI_API_KEY, "gpt-4o-mini"))
    
    if settings.ANTHROPIC_API_KEY:
        provider_registry.register_text_generator("anthropic", AnthropicAdapter(settings.ANTHROPIC_API_KEY))

    if settings.NVIDIA_API_KEY:
        provider_registry.register_text_generator("nvidia", NvidiaAdapter(settings.NVIDIA_API_KEY, settings.NVIDIA_MODEL))
    
    if settings.FAL_API_KEY:
        provider_registry.register_image_generator("fal", FalImageAdapter(settings.FAL_API_KEY))
        provider_registry.register_image_generator("fal-flux-pro", FalImageAdapter(settings.FAL_API_KEY, "fal-ai/flux-pro/v1.1"))
        provider_registry.register_image_generator("fal-flux-dev", FalImageAdapter(settings.FAL_API_KEY, "fal-ai/flux-dev"))
        provider_registry.register_image_generator("fal-nanobanana", FalImageAdapter(settings.FAL_API_KEY, "fal-ai/nanobanana"))
        provider_registry.register_image_generator("fal-seedream", FalImageAdapter(settings.FAL_API_KEY, "fal-ai/seedream-4"))
        
        provider_registry.register_video_generator("minimax", FalVideoAdapter(settings.FAL_API_KEY, "fal-ai/minimax-video-01"))
        provider_registry.register_video_generator("kling", KlingVideoAdapter(settings.FAL_API_KEY))
        provider_registry.register_video_generator("seedance", SeedanceVideoAdapter(settings.FAL_API_KEY))
        
        provider_registry.register_lipsync("wav2lip", Wav2LipFalAdapter(settings.FAL_API_KEY))
    
    if settings.REPLICATE_API_TOKEN:
        provider_registry.register_image_generator("replicate", ReplicateImageAdapter(settings.REPLICATE_API_TOKEN))
        provider_registry.register_video_generator("replicate", ReplicateVideoAdapter(settings.REPLICATE_API_TOKEN))
    
    if settings.ELEVENLABS_API_KEY:
        provider_registry.register_tts("elevenlabs", ElevenLabsAdapter(settings.ELEVENLABS_API_KEY))
    
    if settings.MINIMAX_TTS_API_KEY and settings.MINIMAX_GROUP_ID:
        provider_registry.register_tts("minimax", MiniMaxTTSAdapter(
            settings.MINIMAX_TTS_API_KEY,
            settings.MINIMAX_GROUP_ID
        ))
    
    if settings.GOOGLE_CLOUD_TTS_CREDENTIALS:
        provider_registry.register_tts("google", GoogleTTSAdapter(settings.GOOGLE_CLOUD_TTS_CREDENTIALS))
    
    if settings.SYNC_SO_API_KEY:
        provider_registry.register_lipsync("sync", SyncSoAdapter(settings.SYNC_SO_API_KEY))
    
    if settings.CREATOMATE_API_KEY:
        provider_registry.register_render("creatomate", CreatomateAdapter(settings.CREATOMATE_API_KEY))
    
    if settings.SHOTSTACK_API_KEY:
        provider_registry.register_render("shotstack", ShotstackAdapter(settings.SHOTSTACK_API_KEY))
    
    yield
    
    await close_db()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/storage", StaticFiles(directory=settings.STORAGE_PATH), name="storage")

app.include_router(projects.router)
app.include_router(scenes.router)
app.include_router(jobs.router)
app.include_router(providers.router)
app.include_router(batch.router)


@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}