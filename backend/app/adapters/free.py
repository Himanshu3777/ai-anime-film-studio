"""Free pipeline adapters (no API key, no payment).

Story still needs a free LLM key (Gemini or Nvidia). Everything after
that runs free:
- PollinationsImageAdapter: free anime images, no key
- EdgeTTSAdapter: Microsoft Edge Hindi voices, no key
- FFmpegVideoAdapter: image -> slow zoom/pan motion video, local
- FFmpegRenderAdapter: join scene videos + Hindi audio into final MP4
- NoLipSyncAdapter: pass-through (free pipeline has no lip-sync)

Paid providers (Fal, ElevenLabs, Creatomate...) stay registered when
their keys are present; switching later is only a .env change.
"""
import asyncio
import os
import shutil
import subprocess
import uuid
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx
import structlog

from .base import (
    GenerationResult,
    ImageGenerationAdapter,
    LipSyncAdapter,
    TTSAdapter,
    VideoGenerationAdapter,
    VideoRenderAdapter,
)

logger = structlog.get_logger()

STORAGE = os.environ.get("STORAGE_PATH", "./storage")


def _dir(*parts: str) -> str:
    path = os.path.join(STORAGE, *parts)
    os.makedirs(path, exist_ok=True)
    return path


async def _download(url: str, dest: str) -> str:
    if url.startswith("file://"):
        return url[7:]
    if os.path.exists(url):
        return url
    async with httpx.AsyncClient(timeout=180, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        with open(dest, "wb") as f:
            f.write(resp.content)
    return dest


def _run_ffmpeg(args: List[str]) -> None:
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *args],
        capture_output=True, text=True, timeout=1800,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr[-500:]}")


class PollinationsImageAdapter(ImageGenerationAdapter):
    """Free image generation via Pollinations (no API key)."""

    def get_provider_name(self) -> str:
        return "pollinations-free"

    async def health_check(self) -> bool:
        return True

    async def generate_image(self, prompt, negative_prompt=None, width=1080,
                             height=1920, reference_images=None,
                             lora_model_id=None, controlnet_images=None,
                             seed=None, steps=30, guidance_scale=7.5, **kwargs):
        try:
            full = f"cinematic anime style, {prompt}"
            url = (
                f"https://image.pollinations.ai/prompt/{quote(full)}"
                f"?width={width}&height={height}&model=flux&nologo=true"
            )
            if seed is not None:
                url += f"&seed={seed}"
            dest = os.path.join(_dir("images"), f"{uuid.uuid4().hex}.jpg")
            await _download(url, dest)
            if os.path.getsize(dest) < 5000:
                return GenerationResult(success=False, error="Free image service returned an empty image, retry karo")
            return GenerationResult(success=True, data=f"file://{os.path.abspath(dest)}",
                                    metadata={"provider": "pollinations", "seed": seed})
        except Exception as e:
            logger.error("pollinations_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))

    async def generate_character_references(self, character_description,
                                            num_images=5, **kwargs):
        views = ["front view, neutral expression, full body",
                 "3/4 view, slight smile", "profile view, neutral",
                 "close-up face, emotional expression", "back view, hair detail"]
        results = []
        base = kwargs.get("base_seed", 42)
        for i, view in enumerate(views[:num_images]):
            r = await self.generate_image(
                prompt=f"Character reference sheet, {character_description}, {view}, anime style, high quality",
                width=1024, height=1536, seed=base + i)
            if r.success:
                results.append(r.data)
        return GenerationResult(success=len(results) > 0, data=results,
                                metadata={"count": len(results)})

    async def train_lora(self, character_name, reference_images, **kwargs):
        # Free pipeline: no LoRA training. Same seed + same description
        # keeps the character close; paid Fal LoRA can replace this later.
        return GenerationResult(
            success=True, data=None,
            metadata={"note": "Free mode: LoRA training skipped, seed-lock consistency used"})


class EdgeTTSAdapter(TTSAdapter):
    """Free Hindi voices via Microsoft Edge TTS (no API key)."""

    FEMALE = "hi-IN-SwaraNeural"
    MALE = "hi-IN-MadhurNeural"

    def get_provider_name(self) -> str:
        return "edge-tts-free"

    async def health_check(self) -> bool:
        return True

    def _voice(self, voice_id: str) -> str:
        v = (voice_id or "").lower()
        if "female" in v or "swara" in v or "21m00" in v:
            return self.FEMALE
        if "male" in v or "madhur" in v or "erxwo" in v:
            return self.MALE
        return voice_id if voice_id and "Neural" in voice_id else self.FEMALE

    async def synthesize(self, text, voice_id, language="hi", emotion=None,
                         speed=1.0, pitch=0.0, **kwargs):
        try:
            import edge_tts
            rate = f"{int((speed - 1) * 100):+d}%"
            comm = edge_tts.Communicate(text, self._voice(voice_id), rate=rate)
            chunks = []
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    chunks.append(chunk["data"])
            if not chunks:
                return GenerationResult(success=False, error="Edge TTS returned no audio")
            return GenerationResult(success=True, data=b"".join(chunks),
                                    metadata={"voice": self._voice(voice_id)})
        except Exception as e:
            logger.error("edge_tts_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))

    async def get_voices(self, language="hi"):
        return GenerationResult(success=True, data=[
            {"voice_id": self.FEMALE, "name": "Swara (Hindi female, free)"},
            {"voice_id": self.MALE, "name": "Madhur (Hindi male, free)"},
        ])

    async def clone_voice(self, name, audio_samples, **kwargs):
        return GenerationResult(success=False,
                                error="Voice cloning free mode me nahi hai, ElevenLabs (paid) lagega")


class FFmpegVideoAdapter(VideoGenerationAdapter):
    """Image -> slow zoom/pan motion video with local FFmpeg (free)."""

    def get_provider_name(self) -> str:
        return "ffmpeg-motion-free"

    async def health_check(self) -> bool:
        return shutil.which("ffmpeg") is not None

    async def generate_video(self, image_url, prompt, duration=10.0,
                             reference_images=None, reference_video=None,
                             first_frame=None, last_frame=None,
                             motion_scale=1.0, camera_movement=None, **kwargs):
        try:
            src = await _download(image_url, os.path.join(_dir("images"), f"{uuid.uuid4().hex}.jpg"))
            out = os.path.join(_dir("output", "videos"), f"{uuid.uuid4().hex}.mp4")
            frames = max(int(duration * 30), 30)
            # Ken Burns: slow zoom-in, 1080x1920 vertical
            vf = (
                "scale=2160:3840:force_original_aspect_ratio=increase,"
                "crop=2160:3840,"
                f"zoompan=z='min(zoom+0.0008,1.25)':d={frames}:"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
            )
            await asyncio.to_thread(_run_ffmpeg, [
                "-loop", "1", "-i", src, "-vf", vf,
                "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", out,
            ])
            return GenerationResult(success=True, data=f"file://{os.path.abspath(out)}",
                                    metadata={"provider": "ffmpeg", "duration": duration})
        except Exception as e:
            logger.error("ffmpeg_video_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))

    async def extend_video(self, video_url, prompt, duration=10.0, **kwargs):
        return GenerationResult(success=True, data=video_url,
                                metadata={"note": "Free mode: video extension skipped"})


class NoLipSyncAdapter(LipSyncAdapter):
    """Pass-through: free pipeline keeps scene video as-is."""

    def get_provider_name(self) -> str:
        return "none-free"

    async def health_check(self) -> bool:
        return True

    async def sync(self, video_url, audio_url, **kwargs):
        return GenerationResult(success=True, data=video_url,
                                metadata={"note": "Free mode: lip-sync skipped"})

    async def sync_batch(self, jobs, **kwargs):
        return GenerationResult(success=True,
                                data=[j.get("video_url") for j in jobs])


class FFmpegRenderAdapter(VideoRenderAdapter):
    """Join scene videos + Hindi dialogue audio into one MP4 (free)."""

    def get_provider_name(self) -> str:
        return "ffmpeg-render-free"

    async def health_check(self) -> bool:
        return shutil.which("ffmpeg") is not None

    async def render(self, scenes, output_settings, **kwargs):
        try:
            if not scenes:
                return GenerationResult(success=False, error="Render ke liye koi scene video nahi hai")
            work = _dir("output", "render", uuid.uuid4().hex)
            segments = []
            for i, scene in enumerate(scenes):
                video = await _download(scene["video_url"], os.path.join(work, f"v{i}.mp4"))
                duration = float(scene.get("duration") or 9)
                seg = os.path.join(work, f"seg{i}.mp4")
                audio_url = scene.get("audio_url")
                if audio_url:
                    audio = await _download(audio_url, os.path.join(work, f"a{i}.mp3"))
                    await asyncio.to_thread(_run_ffmpeg, [
                        "-i", video, "-i", audio,
                        "-map", "0:v", "-map", "1:a",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
                        "-c:a", "aac", "-shortest", seg,
                    ])
                else:
                    await asyncio.to_thread(_run_ffmpeg, [
                        "-i", video, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                        "-map", "0:v", "-map", "1:a", "-t", str(duration),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
                        "-c:a", "aac", seg,
                    ])
                segments.append(seg)
            listing = os.path.join(work, "list.txt")
            with open(listing, "w") as f:
                for seg in segments:
                    f.write(f"file '{os.path.abspath(seg)}'\n")
            out = os.path.join(_dir("output"), f"final_{uuid.uuid4().hex}.mp4")
            await asyncio.to_thread(_run_ffmpeg, [
                "-f", "concat", "-safe", "0", "-i", listing,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", out,
            ])
            return GenerationResult(success=True, data=f"file://{os.path.abspath(out)}",
                                    metadata={"provider": "ffmpeg", "scenes": len(scenes)})
        except Exception as e:
            logger.error("ffmpeg_render_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))

    async def create_template(self, name, template_json, **kwargs):
        return GenerationResult(success=True, data=name,
                                metadata={"note": "Free mode: templates not needed"})
