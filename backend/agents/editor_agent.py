"""
EditorAgent — improves flow, clarity, and tone via direct LLM call.
Processes the document in per-section chunks to stay within token limits.
"""

import re
from utils.llm_config import call_llm

SYSTEM = (
    "You are a meticulous document editor. "
    "Improve the text's clarity, flow, and consistency. "
    "Fix grammar and transitions. Return ONLY the improved markdown — no commentary."
)


def edit_document(content: str, tone: str) -> str:
    """Edit the full document, chunked by top-level sections."""
    sections = re.split(r'(?=^#{1,2} )', content, flags=re.MULTILINE)
    if len(sections) <= 1:
        return _edit_chunk(content, tone)

    edited = []
    for section in sections:
        if len(section.strip()) < 80:
            edited.append(section)
        else:
            edited.append(_edit_chunk(section, tone))
    return "\n\n".join(edited)


def _edit_chunk(chunk: str, tone: str) -> str:
    if not chunk.strip():
        return chunk

    result = call_llm(
        SYSTEM,
        f"Edit this section for clarity and {tone} tone. Return improved markdown only:\n\n{chunk[:3000]}",
        max_tokens=1500,
        temperature=0.4,
    )

    # Strip meta-commentary the model might prepend
    result = re.sub(
        r'^(Here is|Here\'s|The edited|I have|Below is|Sure,).*?\n',
        '', result, flags=re.IGNORECASE
    ).strip()

    return result if result else chunk
