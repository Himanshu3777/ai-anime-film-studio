import httpx
import base64
import os
from typing import Optional, Dict, Any, List
from .base import TTSAdapter, GenerationResult
import structlog

logger = structlog.get_logger()


class ElevenLabsAdapter(TTSAdapter):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.elevenlabs.io/v1",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={"xi-api-key": api_key},
            timeout=60.0
        )
        self.default_voice_id = kwargs.get("default_voice_id", "21m00Tcm4TlvDq8ikWAM")
    
    def get_provider_name(self) -> str:
        return "elevenlabs"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.get("/voices")
            return response.status_code == 200
        except Exception as e:
            logger.error("elevenlabs_health_check_failed", error=str(e))
            return False
    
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
        try:
            model_id = kwargs.get("model_id", "eleven_multilingual_v2")
            
            voice_settings = {
                "stability": kwargs.get("stability", 0.5),
                "similarity_boost": kwargs.get("similarity_boost", 0.75),
                "style": kwargs.get("style", 0.0),
                "use_speaker_boost": kwargs.get("use_speaker_boost", True),
                "speed": speed,
            }
            
            if emotion:
                voice_settings["style"] = self._emotion_to_style(emotion)
            
            payload = {
                "text": text,
                "model_id": model_id,
                "voice_settings": voice_settings,
                "output_format": "mp3_44100_128",
            }
            
            response = await self.client.post(
                f"/text-to-speech/{voice_id}",
                json=payload
            )
            
            if response.status_code == 200:
                audio_data = response.content
                return GenerationResult(
                    success=True,
                    data=audio_data,
                    metadata={
                        "voice_id": voice_id,
                        "model": model_id,
                        "size_bytes": len(audio_data),
                        "duration_estimate": len(text) / 15.0
                    }
                )
            else:
                return GenerationResult(
                    success=False,
                    error=f"ElevenLabs API error: {response.status_code} - {response.text}"
                )
        except Exception as e:
            logger.error("elevenlabs_synthesize_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    def _emotion_to_style(self, emotion: str) -> float:
        emotion_styles = {
            "sad": -0.5,
            "happy": 0.5,
            "angry": 0.7,
            "fearful": 0.3,
            "surprised": 0.6,
            "romantic": 0.4,
            "determined": 0.5,
            "hopeful": 0.3,
            "desperate": 0.6,
            "crying": -0.7,
            "smiling_through_tears": 0.2,
        }
        return emotion_styles.get(emotion.lower(), 0.0)
    
    async def get_voices(self, language: str = "hi") -> GenerationResult:
        try:
            response = await self.client.get("/voices")
            if response.status_code == 200:
                voices = response.json().get("voices", [])
                hindi_voices = [
                    v for v in voices
                    if language in v.get("labels", {}).get("language", "").lower()
                    or "hindi" in v.get("name", "").lower()
                    or "indian" in v.get("name", "").lower()
                ]
                return GenerationResult(
                    success=True,
                    data=hindi_voices if hindi_voices else voices[:20]
                )
            return GenerationResult(success=False, error="Failed to fetch voices")
        except Exception as e:
            logger.error("elevenlabs_get_voices_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def clone_voice(
        self,
        name: str,
        audio_samples: List[str],
        **kwargs
    ) -> GenerationResult:
        try:
            files = []
            for i, sample_path in enumerate(audio_samples):
                with open(sample_path, "rb") as f:
                    files.append(("files", (f"sample_{i}.mp3", f.read(), "audio/mpeg")))
            
            data = {"name": name, "description": kwargs.get("description", "")}
            
            response = await self.client.post(
                "/voices/add",
                files=files,
                data=data
            )
            
            if response.status_code == 200:
                return GenerationResult(
                    success=True,
                    data=response.json(),
                    metadata={"voice_name": name}
                )
            return GenerationResult(
                success=False,
                error=f"Voice cloning failed: {response.text}"
            )
        except Exception as e:
            logger.error("elevenlabs_clone_voice_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def close(self):
        await self.client.aclose()


class MiniMaxTTSAdapter(TTSAdapter):
    def __init__(
        self,
        api_key: str,
        group_id: str,
        base_url: str = "https://api.minimax.chat/v1/t2a_v2",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.group_id = group_id
        self.client = httpx.AsyncClient(timeout=60.0)
        self.default_voice_id = kwargs.get("default_voice_id", "male_qn_qingse")
    
    def get_provider_name(self) -> str:
        return "minimax"
    
    async def health_check(self) -> bool:
        try:
            payload = {
                "model": "speech-02-turbo",
                "text": "Hello",
                "voice_setting": {"voice_id": self.default_voice_id}
            }
            response = await self.client.post(
                self.base_url,
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"}
            )
            return response.status_code == 200
        except Exception as e:
            logger.error("minimax_tts_health_check_failed", error=str(e))
            return False
    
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
        try:
            model = kwargs.get("model", "speech-02-hd")
            
            voice_setting = {
                "voice_id": voice_id,
                "speed": speed,
                "vol": kwargs.get("volume", 1.0),
                "pitch": int(pitch * 10),
            }
            
            if emotion:
                voice_setting["emotion"] = self._emotion_to_minimax(emotion)
            
            payload = {
                "model": model,
                "text": text,
                "voice_setting": voice_setting,
                "audio_setting": {
                    "sample_rate": 32000,
                    "bitrate": 128000,
                    "format": "mp3",
                    "channel": 1
                }
            }
            
            response = await self.client.post(
                self.base_url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                audio_base64 = result.get("data", {}).get("audio")
                if audio_base64:
                    audio_data = base64.b64decode(audio_base64)
                    return GenerationResult(
                        success=True,
                        data=audio_data,
                        metadata={
                            "voice_id": voice_id,
                            "model": model,
                            "size_bytes": len(audio_data)
                        }
                    )
            
            return GenerationResult(
                success=False,
                error=f"MiniMax TTS error: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("minimax_tts_synthesize_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    def _emotion_to_minimax(self, emotion: str) -> str:
        emotions = {
            "happy": "happy",
            "sad": "sad",
            "angry": "angry",
            "fearful": "fearful",
            "surprised": "surprised",
            "neutral": "neutral",
        }
        return emotions.get(emotion.lower(), "neutral")
    
    async def get_voices(self, language: str = "hi") -> GenerationResult:
        try:
            payload = {"group_id": self.group_id}
            response = await self.client.post(
                "https://api.minimax.chat/v1/voice/list",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"}
            )
            
            if response.status_code == 200:
                return GenerationResult(success=True, data=response.json())
            return GenerationResult(success=False, error="Failed to fetch voices")
        except Exception as e:
            logger.error("minimax_get_voices_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def clone_voice(
        self,
        name: str,
        audio_samples: List[str],
        **kwargs
    ) -> GenerationResult:
        try:
            files = []
            for i, sample_path in enumerate(audio_samples):
                with open(sample_path, "rb") as f:
                    files.append(("file", (f"sample_{i}.mp3", f.read(), "audio/mpeg")))
            
            data = {
                "voice_id": name.lower().replace(" ", "_"),
                "text": kwargs.get("text", "Sample text for voice cloning"),
                "model": "speech-02-hd"
            }
            
            response = await self.client.post(
                "https://api.minimax.chat/v1/voice_clone",
                files=files,
                data=data,
                headers={"Authorization": f"Bearer {self.api_key}"}
            )
            
            if response.status_code == 200:
                return GenerationResult(success=True, data=response.json())
            return GenerationResult(success=False, error=response.text)
        except Exception as e:
            logger.error("minimax_clone_voice_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def close(self):
        await self.client.aclose()


class GoogleTTSAdapter(TTSAdapter):
    def __init__(
        self,
        credentials_path: str,
        **kwargs
    ):
        super().__init__(None, **kwargs)
        self.credentials_path = credentials_path
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
        
        from google.cloud import texttospeech
        self.client = texttospeech.TextToSpeechAsyncClient()
        self.default_voice_name = kwargs.get("default_voice_name", "hi-IN-Chirp3-HD-Acheron")
    
    def get_provider_name(self) -> str:
        return "google-tts"
    
    async def health_check(self) -> bool:
        try:
            from google.cloud import texttospeech
            synthesis_input = texttospeech.SynthesisInput(text="Hello")
            voice = texttospeech.VoiceSelectionParams(
                language_code="hi-IN",
                name=self.default_voice_name
            )
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MP3
            )
            response = await self.client.synthesize_speech(
                input=synthesis_input, voice=voice, audio_config=audio_config
            )
            return bool(response.audio_content)
        except Exception as e:
            logger.error("google_tts_health_check_failed", error=str(e))
            return False
    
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
        try:
            from google.cloud import texttospeech
            
            synthesis_input = texttospeech.SynthesisInput(text=text)
            voice = texttospeech.VoiceSelectionParams(
                language_code=f"{language}-IN" if language == "hi" else language,
                name=voice_id
            )
            
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MP3,
                speaking_rate=speed,
                pitch=pitch * 20,
            )
            
            if emotion and "chirp" in voice_id.lower():
                audio_config = texttospeech.AudioConfig(
                    audio_encoding=texttospeech.AudioEncoding.MP3,
                    speaking_rate=speed,
                    pitch=pitch * 20,
                    effects_profile_id=["handset-class-device"]
                )
            
            response = await self.client.synthesize_speech(
                input=synthesis_input, voice=voice, audio_config=audio_config
            )
            
            return GenerationResult(
                success=True,
                data=response.audio_content,
                metadata={
                    "voice_id": voice_id,
                    "size_bytes": len(response.audio_content)
                }
            )
        except Exception as e:
            logger.error("google_tts_synthesize_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def get_voices(self, language: str = "hi") -> GenerationResult:
        try:
            from google.cloud import texttospeech
            response = await self.client.list_voices(language_code=f"{language}-IN")
            voices = [
                {"name": v.name, "gender": v.ssml_gender.name, "language_codes": list(v.language_codes)}
                for v in response.voices
            ]
            return GenerationResult(success=True, data=voices)
        except Exception as e:
            logger.error("google_tts_get_voices_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def clone_voice(
        self,
        name: str,
        audio_samples: List[str],
        **kwargs
    ) -> GenerationResult:
        return GenerationResult(
            success=False,
            error="Voice cloning not directly supported via API. Use Google Cloud Console."
        )
    
    async def close(self):
        pass