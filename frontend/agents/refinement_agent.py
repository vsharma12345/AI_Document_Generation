"""
RefinementAgent — identifies and re-writes affected sections on follow-up prompts.
Uses direct LLM calls (sync for planning, async streaming for writing).
"""

import asyncio
import re
import json
from openai import AsyncOpenAI
from utils.llm_config import call_llm, get_async_client, LLM_MODEL
from streaming.fan_out import FanOut

PLANNER_SYSTEM = (
    "You are a document refinement planner. "
    "Given a user instruction and a list of section titles, identify which sections need updating. "
    "Return ONLY a JSON array of 0-based integer indices."
)

WRITER_SYSTEM = (
    "You are an expert document editor. "
    "Refine the given section exactly as instructed. "
    "Return ONLY the improved markdown section."
)


def identify_sections_to_refine(instruction: str, outline: list[dict]) -> list[int]:
    """Return 0-based indices of sections that need updating."""
    titles = json.dumps([s.get("title", "") for s in outline], indent=2)
    raw = call_llm(
        PLANNER_SYSTEM,
        f"Instruction: {instruction}\n\nSections (0-indexed):\n{titles}\n\nReturn JSON array of indices:",
        max_tokens=128,
        temperature=0.2,
    )

    match = re.search(r'\[[\d,\s]*\]', raw)
    if match:
        try:
            indices = json.loads(match.group())
            return [i for i in indices if 0 <= i < len(outline)]
        except (json.JSONDecodeError, TypeError):
            pass

    return list(range(len(outline)))  # Fallback: refine all


def _split_into_sections(content: str) -> list[str]:
    """Split on ## headings, keeping first block (title/summary/TOC) as index 0."""
    parts = re.split(r'(?=^## )', content, flags=re.MULTILINE)
    return parts


async def _refine_section_stream(
    section_text: str,
    instruction: str,
    topic: str,
    idx: int,
    fan_out: FanOut,
    client: AsyncOpenAI,
) -> str:
    await fan_out.emit({
        "type": "section_start",
        "title": f"Refining section {idx + 1}...",
        "index": idx,
        "total": -1,
    })

    accumulated = ""
    try:
        stream = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": WRITER_SYSTEM},
                {
                    "role": "user",
                    "content": (
                        f"Instruction: {instruction}\nTopic: {topic}\n\n"
                        f"Current section:\n{section_text[:2000]}\n\n"
                        "Return the improved section in markdown."
                    ),
                },
            ],
            stream=True,
            max_tokens=1200,
            temperature=0.6,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                token = delta.content
                accumulated += token
                await fan_out.emit({"type": "token", "content": token})
    except Exception as e:
        accumulated = section_text
        await fan_out.emit({"type": "token", "content": f"\n\n*[Refinement error: {e}]*\n\n"})

    await fan_out.emit({"type": "section_end", "index": idx})
    return accumulated


async def refine_document(
    instruction: str,
    current_content: str,
    outline: list[dict],
    topic: str,
    fan_out: FanOut,
) -> str:
    client = get_async_client()

    await fan_out.emit({
        "type": "agent_status",
        "agent": "RefinementAgent",
        "message": "Identifying sections to refine...",
    })

    indices = identify_sections_to_refine(instruction, outline)

    await fan_out.emit({
        "type": "agent_status",
        "agent": "RefinementAgent",
        "message": f"Refining {len(indices)} section(s)...",
    })

    parts = _split_into_sections(current_content)
    result_parts = []

    for i, part in enumerate(parts):
        if i in indices and i < len(outline):
            refined = await _refine_section_stream(part, instruction, topic, i, fan_out, client)
            result_parts.append(refined)
        else:
            result_parts.append(part)

    return "\n\n".join(result_parts)
