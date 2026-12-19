"""Centralized Gemini prompts for the SSB practice backend."""
import json


# --- SRT generation ----------------------------------------------------------
SRT_GENERATION_PROMPT = (
    'Generate exactly 60 distinct Situation Reaction Test practice situations for Indian SSB '
    'preparation. Return JSON only: {"questions":[{"id":1,"situation":"..."}]}. Situations must be '
    'realistic, concise, non-military, and varied across family, travel, workplace, conflict, ethics, '
    'emergencies, teamwork, resource constraints, and responsibility. Do not include answers.'
)
# Backwards-compatible name for any code that imported the original constant.
PROMPT = SRT_GENERATION_PROMPT


# --- WAT word generation -----------------------------------------------------
WAT_WORDS_PROMPT = (
    "You are a psychology officer for the Indian Services Selection Board (SSB). "
    "Generate exactly 60 relevant words/phrases that officer candidates might encounter "
    "or need to demonstrate in SSB Situation Reaction Tests and other psychological assessments. "
    "Words should relate to officer-like qualities: leadership, initiative, decision-making, "
    "teamwork, emotional intelligence, practical skills, integrity, responsibility, communication, "
    "courage, adaptability, problem-solving, and other officer-like traits. "
    "Avoid military jargon; use clear, professional English. "
    'Return STRICT JSON only (no markdown, no commentary) in EXACTLY this shape: '
    '{"words": ["word1", "word2", ...]}'
)


# --- analyze-srt ------------------------------------------------------------
ANALYSIS_DIMENSIONS = [
    "Initiative", "Decision Making", "Practicality", "Responsibility", "Leadership",
    "Teamwork", "Adaptability", "Emotional Stability", "Problem Solving", "Social Awareness",
]

ANALYSIS_STRENGTHS = [
    "You attempted to take ownership rather than wait passively.",
    "Your responses are concise and time-aware.",
    "The situations you addressed show a generally practical focus.",
]

ANALYSIS_IMPROVEMENTS = [
    "State the immediate action before the expected outcome.",
    "Where relevant, mention safe escalation or seeking appropriate help.",
    "Avoid assuming ideal conditions; include a practical contingency.",
]

# Strict JSON schema returned by the analysis endpoint.
ANALYSIS_SCHEMA = (
    '{\n'
    '  "summary": "2-4 sentence overall assessment (decision-making and action-taking pattern)",\n'
    '  "dimensions": [{"name": "<one of the 10 names below>", "score": <int 0-100>} x exactly 10],\n'
    '  "strengths": ["<3 overall strengths>"],\n'
    '  "improvements": ["<3 most concrete overall improvements>"],\n'
    '  "items": [{"id": <int>,\n'
    '             "situation": "<the situation text>",\n'
    '             "response": "<candidate answer verbatim, or No response recorded>",\n'
    '             "score": <int 0-10>,\n'
    '             "feedback": "<what was effective or weak in this specific answer>",\n'
    '             "improvement": "<the one most useful thing to improve in this specific answer>"}]\n'
    '}\n'
)


def analysis_prompt(questions: list, responses: dict) -> str:
    """Build the prompt that asks Gemini to evaluate every SRT response individually.

    Every situation is evaluated against its own response (including blanks), then
    one overall assessment is produced. Returns STRICT JSON in ANALYSIS_SCHEMA shape.
    """
    data = json.dumps({"questions": questions, "responses": responses}, ensure_ascii=False)
    return (
        "You are a senior psychologist preparing a candidate for the Indian SSB Situation Reaction "
        "Test. The candidate has answered some of the 60 situations below. Evaluate EVERY response "
        "individually against its own situation, then give one overall assessment. Be specific and "
        "practical; avoid generic boilerplate. Return STRICT JSON only (no markdown, no commentary) "
        "in EXACTLY this shape:\n"
        + ANALYSIS_SCHEMA
        + "Use exactly these 10 dimension names: " + ", ".join(ANALYSIS_DIMENSIONS) + ".\n"
        + "The items array must contain one entry for EVERY question (all 60), in question order, "
        "including blank responses (score 0, feedback: No response recorded, improvement: answer this "
        "situation with a clear, practical first action). Do not return any text outside the JSON. "
        "Here is the data:\n"
        + data
    )
