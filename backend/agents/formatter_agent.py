"""
FormatterAgent — adds TOC, executive summary, and callout structure
via direct LLM call.
"""

import re
from utils.llm_config import call_llm

SYSTEM = "You are a professional document formatter. Return ONLY clean markdown — no commentary."


def generate_toc(content: str) -> str:
    """Build a markdown TOC from headings found in the document."""
    lines = content.split("\n")
    toc = ["## Table of Contents\n"]
    for line in lines:
        m = re.match(r'^(#{1,3}) (.+)', line)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            anchor = re.sub(r'[^\w\s-]', '', title).lower().replace(' ', '-')
            indent = "  " * (level - 1)
            toc.append(f"{indent}- [{title}](#{anchor})")
    return "\n".join(toc) + "\n\n"


def add_executive_summary(topic: str, content: str) -> str:
    """Generate a short executive summary blockquote."""
    result = call_llm(
        SYSTEM,
        (
            f"Write a 3-sentence executive summary for a document about '{topic}'.\n"
            "Format: a markdown blockquote starting with '> **Executive Summary**'\n"
            "Return ONLY the blockquote.\n\n"
            f"Document start:\n{content[:1500]}"
        ),
        max_tokens=200,
        temperature=0.5,
    )

    result = result.strip()
    if not result.startswith(">"):
        result = "> **Executive Summary**\n>\n> " + result.replace("\n", "\n> ")
    return result + "\n\n"


def format_document(content: str, topic: str, outline: list[dict]) -> str:
    """Assemble final document with summary and TOC prepended."""
    toc = generate_toc(content)
    summary = add_executive_summary(topic, content)

    # Strip duplicate title if present
    body = re.sub(r'^# .+\n\n?', '', content, count=1) if content.startswith("# ") else content

    conclusion_callout = ""
    if "conclusion" not in body.lower()[-600:]:
        conclusion_callout = (
            "\n\n---\n\n"
            "> **Key Takeaways**\n"
            "> This document has provided a comprehensive analysis of the topic.\n"
            "> Refer to the sections above for detailed discussion and recommendations.\n"
        )

    title_line = f"# {topic}\n\n"
    return f"{title_line}{summary}{toc}\n\n{body}{conclusion_callout}"
