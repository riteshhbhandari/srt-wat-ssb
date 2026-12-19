"""Backend configuration and local environment loading."""

from pathlib import Path
import os


BACKEND_DIR = Path(__file__).resolve().parent


def load_env(path: Path) -> None:
    """Load simple KEY=VALUE entries without overriding real environment variables."""
    try:
        with path.open(encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except FileNotFoundError:
        pass


load_env(BACKEND_DIR / ".env")

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8787"))
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
TRUST_PROXY_HEADERS = os.environ.get("TRUST_PROXY_HEADERS", "1") == "1"

RATE_LIMIT = 5
RATE_WINDOW_MS = 60_000
MAX_BODY_BYTES = 2_000
MAX_ANALYSIS_BODY_BYTES = 250_000
