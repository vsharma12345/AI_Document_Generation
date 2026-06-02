"""
ContextAgent — understands whether the user wants a new document or
a refinement, and extracts topic/intent/tone via direct LLM call.
"""

import json
import re
from utils.llm_config import call_llm

SYSTEM = (
    "You are an expert at understanding user intent. "
    "Analyse the prompt and return ONLY a valid JSON object — no markdown, no explanation."
)

_DOC_KEYWORDS = [
    "write", "create", "generate", "draft", "produce", "make",
    "document", "report", "proposal", "plan", "guide", "essay",
    "paper", "article", "summary", "analysis", "research", "study",
]
_REFINE_KEYWORDS = ["update", "change", "improve", "refine", "fix", "modify", "add", "remove"]


def analyze(prompt: str, history: str, has_existing_doc: bool) -> dict:
    """
    Returns:
      intent: "chat" | "new_doc" | "refinement"
      topic: str
      tone: "formal" | "casual" | "technical"
      target_pages: int
      refinement_instruction: str
    """
    existing_note = (
        "The user already has a generated document. "
        "If the prompt asks to change/update/improve/refine anything, set intent to 'refinement'."
        if has_existing_doc else ""
    )

    user_msg = (
        f"Conversation history:\n{history or 'None'}\n\n"
        f"User prompt: {prompt}\n\n"
        f"{existing_note}\n\n"
        "Classify the intent:\n"
        "- 'chat': greetings, questions, casual conversation, anything NOT about creating a document\n"
        "- 'new_doc': explicit request to write/create/generate a document, report, proposal, guide, plan, essay, etc.\n"
        "- 'refinement': request to update/change/improve an existing document\n\n"
        "Return ONLY this JSON:\n"
        '{"intent": "chat" or "new_doc" or "refinement", '
        '"topic": "short topic description", '
        '"tone": "formal" or "casual" or "technical", '
        '"target_pages": <integer 10-60>, '
        '"refinement_instruction": "what to change (empty string for chat/new_doc)"}'
    )

    raw = call_llm(SYSTEM, user_msg, max_tokens=256, temperature=0.3)

    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Fallback — keyword-based detection
    p = prompt.lower()
    is_refinement = has_existing_doc and any(k in p for k in _REFINE_KEYWORDS)
    is_doc = any(k in p for k in _DOC_KEYWORDS)
    return {
        "intent": "refinement" if is_refinement else ("new_doc" if is_doc else "chat"),
        "topic": prompt[:120],
        "tone": "formal",
        "target_pages": 40,
        "refinement_instruction": prompt if is_refinement else "",
    }
