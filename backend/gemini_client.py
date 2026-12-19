"""Small standard-library client for the Gemini generateContent API."""

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .config import MODEL


class GeminiClient:
    """Call Gemini and decode its JSON-only responses."""

    def __init__(self, api_key: str | None = None, timeout: int | None = None) -> None:
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.timeout = timeout or int(os.environ.get("GEMINI_TIMEOUT_SECONDS", "120"))

    def generate_json(self, prompt: str) -> dict:
        """Send a text prompt and return the model's JSON response."""
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured on the server.")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
            f"?key={quote(self.api_key, safe='')}"
        )
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }).encode("utf-8")

        last_status = None
        for attempt in range(1, 4):
            request = Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    raw = data["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(raw)
            except HTTPError as error:
                last_status = error.code
                if error.code not in (429, 500, 502, 503, 504):
                    raise RuntimeError(
                        f"Gemini request failed with status {error.code}."
                    ) from error
                print(
                    f"Gemini request failed with status {error.code}; "
                    f"retry {attempt}/3…",
                    file=sys.stderr,
                )
                time.sleep(3 * attempt)
            except (URLError, OSError) as error:
                raise RuntimeError(f"Gemini request failed: {error}") from error

        raise RuntimeError(
            f"Gemini request failed after retries with status {last_status}."
        )
