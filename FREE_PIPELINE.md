# Free Pipeline (default) + Paid switch (future)

Abhi ke liye poora video free banta hai. Paid provider code me ready
hai, future me sirf `.env` ki DEFAULT_* lines badalni hongi.

## Free mode (abhi)
| Step | Provider | Key |
|---|---|---|
| Story + Hindi dialogue | Gemini ya Nvidia | Free key chahiye (ek hi) |
| Character refs + scene image | Pollinations | Koi key nahi |
| Scene motion video | FFmpeg zoom/pan (local) | Koi key nahi |
| Hindi voice | Edge TTS (Swara/Madhur) | Koi key nahi |
| Lip-sync | Skip (pass-through) | — |
| Final MP4 render | FFmpeg (local) | Koi key nahi |

`.env` me ye lines rakho:
```
DEFAULT_LLM_PROVIDER=nvidia        # ya gemini
DEFAULT_IMAGE_PROVIDER=pollinations
DEFAULT_VIDEO_PROVIDER=ffmpeg
DEFAULT_TTS_PROVIDER=edge
DEFAULT_LIPSYNC_PROVIDER=none
DEFAULT_RENDER_PROVIDER=ffmpeg
```

Farq paid se: character photo par slow zoom/pan hoga, asli motion aur
perfect lip-sync nahi hoga. Face consistency seed + same description se
rakhi jati hai, LoRA training free mode me skip hoti hai.

## Paid mode (future)
Keys `.env` me daal kar sirf ye lines badal do, code change nahi:
```
DEFAULT_IMAGE_PROVIDER=fal
DEFAULT_VIDEO_PROVIDER=minimax     # ya kling / seedance
DEFAULT_TTS_PROVIDER=elevenlabs
DEFAULT_LIPSYNC_PROVIDER=wav2lip   # ya sync
DEFAULT_RENDER_PROVIDER=creatomate # ya shotstack
```
