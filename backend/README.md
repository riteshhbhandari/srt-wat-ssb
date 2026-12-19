# Python backend

This directory contains the standalone SSB Practice API. It uses only the
Python standard library and listens on `127.0.0.1:8787`.

## Structure

- `server.py` — HTTP routes and application entrypoint
- `config.py` — environment loading and server settings
- `gemini_client.py` — Gemini API transport and JSON decoding
- `analysis.py` — SRT scoring and offline fallback analysis
- `pdf_generator.py` — practice and report PDF generation
- `prompts.py` — centralized prompt text and prompt builders

## Run

From the repository root:

```bash
python3 -m backend.server
```

The same command is available as `npm run server`.

For Render, set the service root directory to the repository root and use:

```text
Build Command: pip install -r backend/requirements.txt
Start Command: python3 -m backend.server
```

Do not use a Uvicorn command; this service uses Python's standard-library HTTP
server and does not expose a FastAPI/ASGI `app` object.

Set `GEMINI_API_KEY` in `backend/.env` before using the Gemini-powered
endpoints. The frontend development server proxies `/api` to this backend.
