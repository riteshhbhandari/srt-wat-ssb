"""Fast, network-free tests for the backend's critical behavior."""

import unittest

from .analysis import analyze_srt
from .pdf_generator import build_report_pdf, build_word_pdf


class FailingGemini:
    def generate_json(self, prompt: str) -> dict:
        raise RuntimeError("simulated Gemini outage")


class BackendTests(unittest.TestCase):
    def test_analysis_falls_back_when_gemini_fails(self) -> None:
        result = analyze_srt(
            {
                "questions": [{"id": 1, "situation": "A decision is needed."}],
                "responses": {"1": "I take the first safe practical action."},
            },
            FailingGemini(),
        )
        self.assertIn("summary", result)
        self.assertEqual(len(result["items"]), 1)
        self.assertGreater(result["items"][0]["score"], 0)

    def test_word_pdf_is_a_pdf(self) -> None:
        pdf = build_word_pdf(["Leadership"])
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))

    def test_report_pdf_is_a_pdf(self) -> None:
        pdf = build_report_pdf(
            [{"id": 1, "situation": "A decision is needed."}],
            {"1": "I act calmly."},
            {
                "summary": "Good start.",
                "dimensions": [{"name": "Initiative", "score": 70}],
                "strengths": ["Calm"],
                "improvements": ["Add detail"],
                "items": [{
                    "id": 1,
                    "situation": "A decision is needed.",
                    "response": "I act calmly.",
                    "score": 7,
                    "feedback": "Clear.",
                    "improvement": "Add a contingency.",
                }],
            },
        )
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))


if __name__ == "__main__":
    unittest.main()
