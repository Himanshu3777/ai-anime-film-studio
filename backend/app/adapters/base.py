from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncGenerator
from dataclasses import dataclass
import asyncio


@dataclass
class GenerationResult:
    success: bool
    data: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class BaseAdapter(ABC):
    def __init__(self, api_key: Optional[str] = None, **kwargs):
        self.api_key = api_key
        self.config = kwargs
    
    @abstractmethod
    async def health_check(self) -> bool:
        pass
    
    @abstractmethod
    def get_provider_name(self) -> str:
        pass


class TextGenerationAdapter(BaseAdapter):
    @abstractmethod
    async def generate_story(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def generate_dialogue(
        self,
        scene_context: str,
        character_profiles: List[Dict],
        language: str = "Hindi",
        **kwargs
    ) -> GenerationResult:
        pass


class ImageGenerationAdapter(BaseAdapter):
    @abstractmethod
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1080,
        height: int = 1920,
        reference_images: Optional[List[str]] = None,
        lora_model_id: Optional[str] = None,
        controlnet_images: Optional[List[Dict]] = None,
        seed: Optional[int] = None,
        steps: int = 30,
        guidance_scale: float = 7.5,
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def generate_character_references(
        self,
        character_description: str,
        num_images: int = 5,
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def train_lora(
        self,
        character_name: str,
        reference_images: List[str],
        **kwargs
    ) -> GenerationResult:
        pass


class VideoGenerationAdapter(BaseAdapter):
    @abstractmethod
    async def generate_video(
        self,
        image_url: str,
        prompt: str,
        duration: float = 10.0,
        reference_images: Optional[List[str]] = None,
        reference_video: Optional[str] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        motion_scale: float = 1.0,
        camera_movement: Optional[str] = None,
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def extend_video(
        self,
        video_url: str,
        prompt: str,
        duration: float = 10.0,
        **kwargs
    ) -> GenerationResult:
        pass


class TTSAdapter(BaseAdapter):
    @abstractmethod
    async def synthesize(
        self,
        text: str,
        voice_id: str,
        language: str = "hi",
        emotion: Optional[str] = None,
        speed: float = 1.0,
        pitch: float = 0.0,
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def get_voices(self, language: str = "hi") -> GenerationResult:
        pass
    
    @abstractmethod
    async def clone_voice(
        self,
        name: str,
        audio_samples: List[str],
        **kwargs
    ) -> GenerationResult:
        pass


class LipSyncAdapter(BaseAdapter):
    @abstractmethod
    async def sync(
        self,
        video_url: str,
        audio_url: str,
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def sync_batch(
        self,
        jobs: List[Dict[str, str]],
        **kwargs
    ) -> GenerationResult:
        pass


class VideoRenderAdapter(BaseAdapter):
    @abstractmethod
    async def render(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        pass
    
    @abstractmethod
    async def create_template(
        self,
        name: str,
        template_json: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        pass


class ProviderRegistry:
    def __init__(self):
        self._text_generators: Dict[str, TextGenerationAdapter] = {}
        self._image_generators: Dict[str, ImageGenerationAdapter] = {}
        self._video_generators: Dict[str, VideoGenerationAdapter] = {}
        self._tts_providers: Dict[str, TTSAdapter] = {}
        self._lipsync_providers: Dict[str, LipSyncAdapter] = {}
        self._render_providers: Dict[str, VideoRenderAdapter] = {}
    
    def register_text_generator(self, name: str, adapter: TextGenerationAdapter):
        self._text_generators[name] = adapter
    
    def register_image_generator(self, name: str, adapter: ImageGenerationAdapter):
        self._image_generators[name] = adapter
    
    def register_video_generator(self, name: str, adapter: VideoGenerationAdapter):
        self._video_generators[name] = adapter
    
    def register_tts(self, name: str, adapter: TTSAdapter):
        self._tts_providers[name] = adapter
    
    def register_lipsync(self, name: str, adapter: LipSyncAdapter):
        self._lipsync_providers[name] = adapter
    
    def register_render(self, name: str, adapter: VideoRenderAdapter):
        self._render_providers[name] = adapter
    
    def get_text_generator(self, name: str) -> Optional[TextGenerationAdapter]:
        return self._text_generators.get(name)
    
    def get_image_generator(self, name: str) -> Optional[ImageGenerationAdapter]:
        return self._image_generators.get(name)
    
    def get_video_generator(self, name: str) -> Optional[VideoGenerationAdapter]:
        return self._video_generators.get(name)
    
    def get_tts(self, name: str) -> Optional[TTSAdapter]:
        return self._tts_providers.get(name)
    
    def get_lipsync(self, name: str) -> Optional[LipSyncAdapter]:
        return self._lipsync_providers.get(name)
    
    def get_render(self, name: str) -> Optional[VideoRenderAdapter]:
        return self._render_providers.get(name)


provider_registry = ProviderRegistry()