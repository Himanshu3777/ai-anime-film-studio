from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any, List
from .....adapters import provider_registry
from .....core.config import settings

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("/status")
async def get_providers_status():
    status = {}
    
    for name, adapter in provider_registry._text_generators.items():
        try:
            healthy = await adapter.health_check()
            status[f"text:{name}"] = {"healthy": healthy, "provider": adapter.get_provider_name()}
        except Exception as e:
            status[f"text:{name}"] = {"healthy": False, "error": str(e)}
    
    for name, adapter in provider_registry._image_generators.items():
        try:
            healthy = await adapter.health_check()
            status[f"image:{name}"] = {"healthy": healthy, "provider": adapter.get_provider_name()}
        except Exception as e:
            status[f"image:{name}"] = {"healthy": False, "error": str(e)}
    
    for name, adapter in provider_registry._video_generators.items():
        try:
            healthy = await adapter.health_check()
            status[f"video:{name}"] = {"healthy": healthy, "provider": adapter.get_provider_name()}
        except Exception as e:
            status[f"video:{name}"] = {"healthy": False, "error": str(e)}
    
    for name, adapter in provider_registry._tts_providers.items():
        try:
            healthy = await adapter.health_check()
            status[f"tts:{name}"] = {"healthy": healthy, "provider": adapter.get_provider_name()}
        except Exception as e:
            status[f"tts:{name}"] = {"healthy": False, "error": str(e)}
    
    for name, adapter in provider_registry._lipsync_providers.items():
        try:
            healthy = await adapter.health_check()
            status[f"lipsync:{name}"] = {"healthy": healthy, "provider": adapter.get_provider_name()}
        except Exception as e:
            status[f"lipsync:{name}"] = {"healthy": False, "error": str(e)}
    
    for name, adapter in provider_registry._render_providers.items():
        try:
            healthy = await adapter.health_check()
            status[f"render:{name}"] = {"healthy": healthy, "provider": adapter.get_provider_name()}
        except Exception as e:
            status[f"render:{name}"] = {"healthy": False, "error": str(e)}
    
    return {
        "configured_providers": list(status.keys()),
        "defaults": {
            "llm": settings.DEFAULT_LLM_PROVIDER,
            "image": settings.DEFAULT_IMAGE_PROVIDER,
            "video": settings.DEFAULT_VIDEO_PROVIDER,
            "tts": settings.DEFAULT_TTS_PROVIDER,
            "lipsync": settings.DEFAULT_LIPSYNC_PROVIDER,
            "render": settings.DEFAULT_RENDER_PROVIDER
        },
        "status": status
    }


@router.get("/tts/voices")
async def get_tts_voices(provider: str = "elevenlabs"):
    adapter = provider_registry.get_tts(provider)
    if not adapter:
        raise HTTPException(status_code=404, detail=f"TTS provider '{provider}' not configured")
    
    result = await adapter.get_voices("hi")
    if not result.success:
        raise HTTPException(status_code=500, detail=result.error)
    
    return {"provider": provider, "voices": result.data}