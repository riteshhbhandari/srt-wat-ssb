"""SRT response analysis and deterministic fallback scoring."""

from typing import Any

from .gemini_client import GeminiClient
from .prompts import (
    ANALYSIS_DIMENSIONS,
    ANALYSIS_IMPROVEMENTS,
    ANALYSIS_STRENGTHS,
    analysis_prompt,
)


def _js_round_half_up(value: float) -> int:
    """Match JavaScript Math.round() for the non-negative values used here."""
    return int(value + 0.5)


def _validate_analysis(data: Any) -> bool:
    """Check the minimum shape required by the frontend."""
    if not isinstance(data, dict):
        return False
    dimensions = data.get("dimensions")
    items = data.get("items")
    required_item_keys = {"id", "situation", "response", "score", "feedback", "improvement"}
    return (
        isinstance(data.get("summary"), str)
        and isinstance(dimensions, list)
        and len(dimensions) == 10
        and all(
            isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and isinstance(item.get("score"), (int, float))
            for item in dimensions
        )
        and isinstance(data.get("strengths"), list)
        and len(data["strengths"]) == 3
        and isinstance(data.get("improvements"), list)
        and len(data["improvements"]) == 3
        and isinstance(items, list)
        and len(items) >= 1
        and all(isinstance(item, dict) and required_item_keys <= item.keys() for item in items)
    )


def _item_heuristic(question: dict, response: str) -> dict:
    """Produce a deterministic evaluation when an AI evaluation is unavailable."""
    response = response if isinstance(response, str) else ""
    word_count = len(response.split()) if response.strip() else 0
    if not response.strip():
        score, feedback = 0, "No response recorded."
        improvement = "Answer the situation with a clear, practical first action."
    elif word_count < 8:
        score, feedback = min(5, max(1, word_count)), "Very brief; the immediate action is not visible."
        improvement = "Name your first concrete action and what happens next."
    elif word_count <= 14:
        score, feedback = 6, "A practical response, but it can be more specific."
        improvement = "Give the exact first step and how you would involve others."
    else:
        score, feedback = 8, "A well-developed, action-oriented response."
        improvement = "Add a small contingency in case the ideal conditions change."
    return {
        "id": question.get("id"),
        "situation": question.get("situation", ""),
        "response": response if response.strip() else "No response recorded.",
        "score": score,
        "feedback": feedback,
        "improvement": improvement,
    }


def _fill_items(questions: list, responses: dict, ai_items: list) -> list:
    """Return one evaluation per question in the original question order."""
    by_id = {str(item.get("id")): item for item in ai_items if isinstance(item, dict)}
    items = []
    for question in questions:
        if not isinstance(question, dict):
            continue
        question_id = str(question.get("id"))
        response = responses.get(question_id)
        if not isinstance(response, str):
            response = ""
        item = by_id.get(question_id)
        if isinstance(item, dict):
            item.setdefault("response", response if response.strip() else "No response recorded.")
            items.append(item)
        else:
            items.append(_item_heuristic(question, response))
    return items


def _analyze_srt_heuristic(body: dict) -> dict:
    """Build a complete fallback report without making a network request."""
    questions = body.get("questions") if isinstance(body.get("questions"), list) else []
    responses = body.get("responses") if isinstance(body.get("responses"), dict) else {}

    answered = [value for value in responses.values() if isinstance(value, str) and value.strip()]
    word_counts = [len(value.split()) for value in answered]
    average = sum(word_counts) / max(len(word_counts), 1) if word_counts else 0

    if answered:
        summary = (
            "Your responses indicate an engaged, action-oriented approach. The strongest practice "
            "opportunity is making the first practical step explicit, then showing calm coordination "
            "with others. "
            + (
                "Several answers are quite brief, so add enough context to show your reasoning."
                if average < 12
                else "Your response length is generally sufficient; focus on keeping it direct."
            )
        )
    else:
        summary = "There were no written responses to assess. Complete more situations to receive more useful practice feedback."

    dimensions = [
        {"name": name, "score": min(86, max(45, _js_round_half_up(60 + average + (index * 7) % 17)))}
        for index, name in enumerate(ANALYSIS_DIMENSIONS)
    ]
    return {
        "summary": summary,
        "dimensions": dimensions,
        "strengths": list(ANALYSIS_STRENGTHS),
        "improvements": list(ANALYSIS_IMPROVEMENTS),
        "items": [
            _item_heuristic(question, responses.get(str(question.get("id")), ""))
            for question in questions
            if isinstance(question, dict)
        ],
    }


def analyze_srt(body: dict, gemini: GeminiClient) -> dict:
    """Use Gemini when possible and return a complete deterministic fallback on failure."""
    questions = body.get("questions") if isinstance(body.get("questions"), list) else []
    responses = body.get("responses") if isinstance(body.get("responses"), dict) else {}
    if not questions:
        return {}
    try:
        data = gemini.generate_json(analysis_prompt(questions, responses))
        if _validate_analysis(data):
            data["items"] = _fill_items(questions, responses, data.get("items") or [])
            return data
        print("Gemini analysis had an unexpected shape; using heuristic.")
    except Exception as error:  # noqa: BLE001 - fallback is intentional
        print(f"Gemini analysis failed: {error}")
    return _analyze_srt_heuristic(body)

