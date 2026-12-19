#!/usr/bin/env python3
"""HTTP entrypoint for the SSB Practice backend.

The implementation is split into focused modules:
  config.py          environment and server settings
  gemini_client.py   Gemini API transport
  analysis.py        SRT analysis and fallback scoring
  pdf_generator.py   word-list and report PDF creation
  prompts.py         LLM prompt text
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .analysis import analyze_srt
from .config import (
    HOST,
    MAX_ANALYSIS_BODY_BYTES,
    MAX_BODY_BYTES,
    MODEL,
    PORT,
    RATE_LIMIT,
    RATE_WINDOW_MS,
    TRUST_PROXY_HEADERS,
)
from .gemini_client import GeminiClient
from .pdf_generator import build_report_pdf, build_word_pdf
from .prompts import PROMPT, WAT_WORDS_PROMPT


gemini = GeminiClient()


# ---------------------------------------------------------------------------
# Request limiting
# ---------------------------------------------------------------------------

_rate_hits: dict[str, list[float]] = {}
_rate_lock = threading.Lock()


def rate_limit(ip_address: str) -> bool:
    """Allow at most RATE_LIMIT generation requests per IP per time window."""
    now_ms = time.time() * 1000
    with _rate_lock:
        active = [
            timestamp
            for timestamp in _rate_hits.get(ip_address, [])
            if now_ms - timestamp < RATE_WINDOW_MS
        ]
        if len(active) >= RATE_LIMIT:
            return False
        active.append(now_ms)
        _rate_hits[ip_address] = active
        return True


def client_ip(handler: BaseHTTPRequestHandler) -> str:
    """Return the client IP, trusting proxy headers only behind a trusted proxy."""
    if TRUST_PROXY_HEADERS:
        forwarded_for = handler.headers.get("X-Forwarded-For", "")
        if forwarded_for:
            return forwarded_for.split(",", 1)[0].strip()
        real_ip = handler.headers.get("X-Real-IP", "").strip()
        if real_ip:
            return real_ip
    return handler.client_address[0]


# ---------------------------------------------------------------------------
# Gemini-backed operations
# ---------------------------------------------------------------------------

def generate_srt() -> dict:
    """Generate a fresh set of SRT situations."""
    return gemini.generate_json(PROMPT)


def generate_words() -> dict:
    """Generate and validate a fresh set of 60 WAT words."""
    data = gemini.generate_json(WAT_WORDS_PROMPT)
    words = data.get("words") if isinstance(data, dict) else None
    if (
        not isinstance(words, list)
        or len(words) != 60
        or not all(isinstance(word, str) and word.strip() for word in words)
    ):
        raise RuntimeError("The generated word set was incomplete. Please generate a new set.")
    return {"words": words}


# ---------------------------------------------------------------------------
# HTTP response helpers
# ---------------------------------------------------------------------------

class ApiHandler(BaseHTTPRequestHandler):
    """Route API requests and serialize JSON or PDF responses."""

    server_version = "SSBPractice/1.0"

    def _send_json(self, status: int, value: object, headers: dict[str, str] | None = None) -> None:
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, header_value in (headers or {}).items():
            self.send_header(name, header_value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_pdf(self, pdf_bytes: bytes, filename: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(pdf_bytes)))
        self.end_headers()
        self.wfile.write(pdf_bytes)

    def _read_json_body(self, limit: int) -> dict | None:
        """Read and decode a request body, returning None for invalid JSON."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > limit:
            self._send_json(413, {"error": "Request too large"})
            return None
        raw_body = self.rfile.read(length) if length else b""
        try:
            payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid request"})
            return None
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "Invalid request"})
            return None
        return payload

    def do_GET(self) -> None:
        if self.path == "/api/health":
            return self._send_json(200, {"status": "ok", "model": MODEL})
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path not in POST_ROUTES:
            return self._send_json(404, {"error": "Not found"})
        if self.path in RATE_LIMITED_ROUTES and not rate_limit(client_ip(self)):
            return self._send_json(
                429,
                {"error": "Too many requests. Try again in a minute."},
                {"Retry-After": "60"},
            )

        limit = MAX_ANALYSIS_BODY_BYTES if self.path in LARGE_BODY_ROUTES else MAX_BODY_BYTES
        payload = self._read_json_body(limit)
        if payload is None:
            return

        try:
            if self.path == "/api/generate-srt":
                return self._send_json(200, generate_srt())
            if self.path == "/api/generate-words":
                return self._send_json(200, generate_words())
            if self.path == "/api/analyze-srt":
                return self._send_json(200, analyze_srt(payload, gemini))
            if self.path == "/api/word-pdf":
                words = payload.get("words")
                if not isinstance(words, list) or not all(isinstance(word, str) for word in words):
                    return self._send_json(400, {"error": "Invalid word list."})
                return self._send_pdf(build_word_pdf(words), "SSB-60-Word-Practice-Test.pdf")
            if self.path == "/api/psychology-words":
                words = generate_words()["words"]
                return self._send_pdf(build_word_pdf(words), "SSB-Psychology-Words.pdf")
            if self.path == "/api/report-pdf":
                return self._handle_report_pdf(payload)
        except Exception as error:  # noqa: BLE001 - convert backend failures to API responses
            print(f"Error handling POST {self.path}: {error}", file=sys.stderr)
            self._send_json(502, {"error": "Request failed. Please try again."})

    def _handle_report_pdf(self, payload: dict) -> None:
        questions = payload.get("questions")
        responses = payload.get("responses")
        analysis = payload.get("analysis")
        if (
            not isinstance(questions, list)
            or not isinstance(responses, dict)
            or not isinstance(analysis, dict)
        ):
            return self._send_json(400, {"error": "Invalid report payload."})
        self._send_pdf(
            build_report_pdf(questions, responses, analysis),
            "SSB-SRT-Analysis-Report.pdf",
        )


POST_ROUTES = {
    "/api/generate-srt",
    "/api/generate-words",
    "/api/analyze-srt",
    "/api/word-pdf",
    "/api/psychology-words",
    "/api/report-pdf",
}
RATE_LIMITED_ROUTES = {
    "/api/generate-srt",
    "/api/generate-words",
    "/api/analyze-srt",
    "/api/psychology-words",
    "/api/word-pdf",
    "/api/report-pdf",
}
LARGE_BODY_ROUTES = {"/api/analyze-srt", "/api/report-pdf"}


def run_server() -> None:
    """Start the threaded local HTTP server."""
    server = ThreadingHTTPServer((HOST, PORT), ApiHandler)
    print(f"SRT API listening on http://{HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
