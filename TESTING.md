# Testing Report - 2026-12-11

Run: `cd backend && python -m pytest tests/ -v`
Result: **26 passed**

## Unit tests (`tests/test_unit.py`, 11 tests)
Story JSON parsing (plain, markdown fence, surrounding text, invalid),
settings default SECRET_KEY, project duration bounds incl. long video 1800s,
adult-only character age, scene/dialogue from LLM JSON without character_id,
dialogue time validation, Nvidia adapter config.

## Integration tests (`tests/test_integration.py`, 8 tests)
Health/root, project CRUD preserving genre, validation 422,
character + scene flow, providers status with zero API keys,
generate-story without LLM key returns clean 503, unknown project 404,
pagination bounds.

## System + security tests (`tests/test_system_security.py`, 7 tests)
Full flow create project -> characters -> scenes -> jobs -> providers -> batch
with zero API keys, security headers, CORS not wildcard,
no hardcoded API keys in repo, `.gitignore` blocks `.env`,
SQL injection title stored not executed, XSS title returned as JSON.

## Security scans
- Bandit (`bandit -r backend/app frontend/app.py -ll`): **no issues**, 6045 lines scanned.
- pip-audit: old 2024 pins had 139 known vulnerabilities in 6 packages.
  Fixed in this pass: `python-dotenv` 1.0.1 -> 1.2.2, `aiohttp` 3.10.5 -> 3.13.4,
  `python-multipart` 0.0.12 -> 0.0.31, removed unused `pyjwt`/`bcrypt`,
  removed non-existent `streamlit-websocket==0.1.0` from backend requirements,
  `openai` 1.54.0 -> 1.59.7 (1.54 crashes with httpx 0.28).
  Remaining: `starlette` CVEs via `fastapi==0.115.0` and `pytest` CVE -
  upgrade FastAPI/Starlette together in a separate pass with a Docker rebuild test.

## Bugs found by testing and fixed
1. Default `SECRET_KEY` was 31 chars, `min_length=32` - backend crashed with no `.env`.
2. Missing storage directory crashed startup (`StaticFiles` mount). Now created on startup.
3. Route relative imports had too many dots (`.....` / `....`, correct is `...`).
4. Frontend `API_BASE` hardcoded to localhost, ignoring Docker `http://backend:8000`.
5. Story JSON parser crashed on markdown-fenced LLM output.
6. LLM emotion words (`love`, `sadness`, `joy`...) did not match the `EmotionType` enum.
   Added synonym mapping and fixed the prompt to list exact enum values.
7. LLM scene JSON has `character_name`, schema required `character_id` UUID - always failed.
8. Project creation hardcoded genre to Romantic Drama, ignoring user selection.
9. Long-video duration capped at 300s in schema, frontend allows 1800s.
10. Batch stitch used `render_adapter` before it was initialised (None crash).
11. Long-story generation was a silent `pass` stub producing empty videos.
12. `openai==1.54.0` + `httpx==0.28.1` incompatible (`proxies` TypeError) -
    adding an Nvidia/OpenAI key would crash backend startup.
13. Broken proxy env vars crashed OpenAI/Nvidia adapter init - now `trust_env=False`.
14. CORS was `allow_origins=["*"]` with credentials. Now `CORS_ORIGINS` env, localhost default.
15. No auth on any endpoint. Added optional `APP_API_KEY` (`X-API-Key` header,
    enforced only when set in `.env`, frontend sends it when configured).
16. Pagination `limit`/`skip` unbounded. Now `limit` 1-100, `skip` >= 0.
17. Character age allowed minors (`ge=1`). Now adult only (`ge=18`).
18. `streamlit-websocket==0.1.0` does not exist on PyPI and broke backend installs.
