# API Keys Guide - AI Anime Film Studio

Keys go in `.env` on your PC only. Never paste a key in chat, never commit `.env` to GitHub (`.gitignore` already blocks it).

Muse cannot generate these keys for you. Each provider needs your own account, email verification, and for paid providers a payment method. Muse can use a key here only through the Secure Vault connect flow, and a key stored there cannot be read back or copied into your PC `.env` - for Docker on your PC, put your own key in `.env` yourself.

## Minimum to generate a video

One provider per category is required. Without a category, that pipeline step fails.

| Category | Provider | Cost | Where to get it | Env var |
|---|---|---|---|---|
| Story / dialogue LLM | Nvidia NIM | Free tier available | https://build.nvidia.com/ | `NVIDIA_API_KEY`, set `DEFAULT_LLM_PROVIDER=nvidia` |
| Story / dialogue LLM | Google Gemini | Free tier | https://aistudio.google.com/ | `GEMINI_API_KEY`, set `DEFAULT_LLM_PROVIDER=gemini` |
| Anime images + image-to-video + Wav2Lip | Fal.ai | Pay per use | https://fal.ai/ | `FAL_API_KEY` |
| Hindi TTS | ElevenLabs | Free tier 10K chars/month, then paid | https://elevenlabs.io/ | `ELEVENLABS_API_KEY` |
| Lip-sync | Sync.so | Paid, hobbyist plan | https://sync.so/ | `SYNC_SO_API_KEY` |
| Final render | Creatomate | Paid | https://creatomate.com/ | `CREATOMATE_API_KEY` |

## Optional / alternatives

- OpenAI (`OPENAI_API_KEY`), Anthropic (`ANTHROPIC_API_KEY`) - alternative LLM, paid.
- Replicate (`REPLICATE_API_TOKEN`) - alternative images/video, pay per use.
- MiniMax (`MINIMAX_API_KEY`, `MINIMAX_TTS_API_KEY` + `MINIMAX_GROUP_ID`), Runway (`RUNWAY_API_KEY`) - alternative video/TTS.
- Shotstack (`SHOTSTACK_API_KEY`), JSON2Video (`JSON2VIDEO_API_KEY`) - alternative render.
- Google Cloud TTS (`GOOGLE_CLOUD_TTS_CREDENTIALS`) - needs a Google Cloud service account JSON file.

## Cheapest working setup

1. LLM: Nvidia NIM or Gemini free tier - story works today.
2. Images/video: Fal.ai - one key covers images, MiniMax/Kling/Seedance video, and Wav2Lip lip-sync, so Sync.so can be skipped at first (`DEFAULT_LIPSYNC_PROVIDER=wav2lip`).
3. TTS: ElevenLabs free tier for a first 65-second episode.
4. Render: Creatomate or Shotstack paid plan is still needed for the final MP4 step in this codebase. There is no free local FFmpeg render path yet - that is the biggest missing piece for a fully free pipeline.

## Check what is configured

With Docker running, open http://localhost:8000/providers/status
Only providers with a key in `.env` are registered. An empty status means no keys are loaded - check that `.env` sits beside `docker-compose.yml` and restart with `docker compose up -d --build`.
