"""
WriterAgent — writes the document section-by-section, streaming tokens
live through an asyncio.Queue fan-out architecture.
"""

import asyncio
import re
from typing import AsyncGenerator
from openai import AsyncOpenAI
from utils.llm_config import get_async_client, LLM_MODEL
from streaming.fan_out import FanOut


SYSTEM_PROMPT = """You are an expert long-form document writer producing professional research reports identical in depth and structure to published industry guides.

HEADING HIERARCHY:
- ## Section Title  (main section — already provided to you)
- ### X.Y Sub-Section Title  (numbered sub-sections, e.g. "### 4.1 Leading Platforms")
- #### Named Item Title  (individual tools, platforms, methods, case studies — e.g. "#### Zapier — AI-Powered Workflow Automation")

MANDATORY CONTENT RULES — follow ALL of these every section:
1. INTRO PARAGRAPH: Start the ## section with 2-4 sentences of body text BEFORE any ### heading. Never jump straight to a sub-heading.
2. NAMED ITEMS: For every specific tool, platform, company, framework, or method discussed — give it an #### heading followed by a 3-5 sentence description paragraph covering what it is, key features, differentiators, and pricing/availability if relevant.
3. COMPARISON TABLE: Whenever you cover 3 or more comparable items (tools, platforms, options), include a markdown table immediately after them:
   | Column | Column | Column |
   |--------|--------|--------|
   | value  | value  | value  |
4. CALLOUT BOX: End each section (or place mid-section) with exactly one callout box using this blockquote format:
   > **KEY FINDING:** statistic or strategic insight with source citation in parentheses.
   Label options: KEY FINDING, STRATEGY NOTE, INDUSTRY BENCHMARK, IMPLEMENTATION TIP, PREDICTION.
5. BULLET LISTS: Use bullet points (- item) for capability lists, selection criteria, feature enumerations.
6. Be thorough — write 600-900 words of actual content per section (excluding table rows).

Write in a formal, authoritative professional style with specific data, named examples, and concrete statistics."""


async def write_section(
    section: dict,
    section_index: int,
    total_sections: int,
    topic: str,
    tone: str,
    document_so_far: str,
    fan_out: FanOut,
    client: AsyncOpenAI,
) -> str:
    """Stream one section to fan_out and return the accumulated text."""

    title = section.get("title", f"Section {section_index + 1}")
    key_points = section.get("key_points", [])
    subtopics = section.get("subtopics", [])

    subtopic_text = ""
    if subtopics:
        subtopic_text = "\nSubtopics to cover:\n" + "\n".join(
            f"  - {st.get('title', '')}: {', '.join(st.get('key_points', []))}"
            for st in subtopics
        )

    key_point_text = ""
    if key_points:
        key_point_text = "\nKey points:\n" + "\n".join(f"  - {kp}" for kp in key_points)

    context_hint = ""
    if document_so_far:
        # Provide last ~400 chars for continuity
        context_hint = f"\n\nPrevious content ends with:\n...{document_so_far[-400:]}"

    user_prompt = (
        f"Write section {section_index + 1} of {total_sections} for a document about: {topic}\n"
        f"Tone: {tone}\n\n"
        f"Section title: {title}"
        f"{key_point_text}"
        f"{subtopic_text}"
        f"{context_hint}\n\n"
        "STRUCTURE REQUIRED:\n"
        "1. Do NOT write the section title or any ## heading — it is already placed for you. "
        "Begin directly with an introductory paragraph (3-4 sentences).\n"
        "2. Use ### X.Y numbered sub-headings for each major sub-topic.\n"
        "3. For each specific tool/platform/method/case — use #### Name heading + 3-5 sentence description.\n"
        "4. Include at least one markdown comparison table (| Col | Col |) if the section covers multiple items.\n"
        "5. End with one > **CALLOUT LABEL:** blockquote box with a key stat or strategic insight.\n"
        "Write 600-900 words of body content. Be specific, data-driven, and professional."
    )

    await fan_out.emit({
        "type": "section_start",
        "title": title,
        "index": section_index,
        "total": total_sections,
    })

    # Emit the ## section heading deterministically so every section is
    # guaranteed exactly one main heading (the model is unreliable about this).
    # Leading newlines ensure the ## always starts on a fresh line, even when the
    # previous section's final token didn't end with one (otherwise it merges
    # into the prior paragraph and is never parsed as a heading).
    heading_md = f"\n\n## {section_index + 1}. {title}\n\n"
    accumulated = heading_md
    await fan_out.emit({"type": "token", "content": heading_md})

    # Buffer the start of the model's output so we can drop a stray top-level
    # (# / ##) heading if it ignores the instruction — prevents duplicate TOC entries.
    head_buffer = ""
    head_checked = False

    def _strip_leading_heading(text: str) -> str:
        body = text.lstrip("\n")
        first_line, sep, rest = body.partition("\n")
        if re.match(r'^#{1,2} ', first_line.lstrip()):
            return rest
        return body

    try:
        stream = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
            max_tokens=3000,
            temperature=0.7,
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                token = delta.content
                if not head_checked:
                    head_buffer += token
                    # Wait for the first full line before deciding
                    if "\n" in head_buffer or len(head_buffer) > 200:
                        emit_text = _strip_leading_heading(head_buffer)
                        head_checked = True
                        head_buffer = ""
                        if emit_text:
                            accumulated += emit_text
                            await fan_out.emit({"type": "token", "content": emit_text})
                    continue
                accumulated += token
                await fan_out.emit({"type": "token", "content": token})

        # Flush if the stream ended before a newline was seen
        if not head_checked and head_buffer:
            emit_text = _strip_leading_heading(head_buffer)
            if emit_text:
                accumulated += emit_text
                await fan_out.emit({"type": "token", "content": emit_text})

    except Exception as e:
        error_msg = f"\n\n*[Error generating section: {str(e)}]*\n\n"
        accumulated += error_msg
        await fan_out.emit({"type": "token", "content": error_msg})

    await fan_out.emit({"type": "section_end", "index": section_index})
    return accumulated


async def write_document(
    outline: list[dict],
    topic: str,
    tone: str,
    fan_out: FanOut,
) -> str:
    """Write all sections sequentially, streaming each one. Returns full markdown."""
    client = get_async_client()
    full_content = f"# {topic}\n\n"
    total = len(outline)

    await fan_out.emit({
        "type": "agent_status",
        "agent": "WriterAgent",
        "message": f"Writing {total} sections...",
    })

    # Emit the H1 title first so docx_consumer can extract it for the cover page
    await fan_out.emit({"type": "token", "content": f"# {topic}\n\n"})

    for idx, section in enumerate(outline):
        section_text = await write_section(
            section=section,
            section_index=idx,
            total_sections=total,
            topic=topic,
            tone=tone,
            document_so_far=full_content,
            fan_out=fan_out,
            client=client,
        )
        full_content += section_text + "\n\n"

    return full_content
