"""
ResearchAgent — creates a detailed document outline via direct LLM call.
"""

import json
import re
from utils.llm_config import call_llm

SYSTEM = (
    "You are a senior document architect. "
    "Design comprehensive, professional outlines for long-form documents of ANY type "
    "(proposals, reports, business plans, whitepapers, research papers, guides, etc.). "
    "Return ONLY valid JSON — no markdown fences, no extra text."
)


def create_outline(topic: str, tone: str, target_pages: int) -> list[dict]:
    """
    Returns a list of section dicts:
      [{"title": str, "level": 1, "key_points": [str], "subtopics": [...]}, ...]
    """
    # Sections scale dynamically with the requested length (8 min, 20 max).
    sections_count = max(8, min(20, target_pages // 3))

    user_msg = (
        f"Design a comprehensive outline for a long-form document of {target_pages}+ pages.\n\n"
        f"DOCUMENT TOPIC: {topic}\n"
        f"TONE: {tone}\n"
        f"TARGET LENGTH: {target_pages} pages\n\n"
        "STEP 1 — Infer the DOCUMENT TYPE from the topic "
        "(e.g., proposal, report, business plan, whitepaper, research paper, guide).\n\n"
        "REQUIREMENTS:\n"
        f"1. Generate EXACTLY {sections_count} unique top-level sections that fully cover the "
        "topic with no overlap and NO repeated titles or themes.\n"
        "2. Order sections logically for the inferred DOCUMENT TYPE:\n"
        "   - Begin with an opening section (Executive Summary / Introduction / Overview).\n"
        "   - End with a closing section (Conclusion / Recommendations / Next Steps).\n"
        "   - Arrange middle sections in a natural progression "
        "(context -> analysis -> solution -> implementation -> evaluation).\n"
        "3. For EACH section provide 3-5 subtopics. Subtopics must be NAMED, specific items "
        "where applicable (real tools, platforms, frameworks, case studies, phases, or metrics) "
        "— e.g. 'Zapier — AI Workflow Automation', 'Phase 1 — Discovery & Assessment'.\n"
        "4. key_points must be concrete and descriptive — include data points, named examples, "
        "statistics, or specific concepts. Never use vague phrases like 'discuss X'.\n"
        "5. For every section that compares multiple items (tools, platforms, methods, options), "
        "add a subtopic titled 'Comparison Table' with key_points listing the table columns.\n"
        "6. Include at least one subtopic per section suited to a callout box "
        "(a key finding, benchmark stat, strategic note, or industry prediction).\n"
        f"7. Scale depth to the page target: for {target_pages}+ pages, give each section richer "
        "key_points and the full 3-5 subtopics so the content fills the length.\n\n"
        "Return ONLY a JSON array. Each element:\n"
        '{"title": str, "level": 1, "key_points": [3-5 strings], '
        '"subtopics": [{"title": str, "key_points": [2-3 strings]}]}\n\n'
        f"Generate exactly {sections_count} unique sections — comprehensive, professional, and "
        f"deep enough to fill {target_pages}+ pages."
    )

    raw = call_llm(SYSTEM, user_msg, max_tokens=4096, temperature=0.5)

    match = re.search(r"\[.*\]", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return _fallback_outline(topic, sections_count)


def _fallback_outline(topic: str, count: int) -> list[dict]:
    # Unique section pool (no repeats); "Conclusion and Summary" is always appended last.
    pool = [
        "Introduction and Overview",
        "Background and Context",
        "Core Concepts and Principles",
        "Detailed Analysis",
        "Key Challenges and Considerations",
        "Best Practices and Recommendations",
        "Case Studies and Examples",
        "Implementation Strategies",
        "Methodologies and Frameworks",
        "Comparative Evaluation",
        "Risk Assessment and Mitigation",
        "Tools and Technologies",
        "Industry Applications and Use Cases",
        "Performance Metrics and Evaluation",
        "Regulatory and Ethical Considerations",
        "Stakeholder Perspectives",
        "Strategic Roadmap and Planning",
        "Limitations and Open Questions",
        "Future Trends and Directions",
    ]
    n = max(1, count)
    sections = pool[: n - 1] + ["Conclusion and Summary"] if n > 1 else ["Conclusion and Summary"]
    return [
        {
            "title": s,
            "level": 1,
            "key_points": [f"Discuss key aspects of {s.lower()}", "Provide supporting evidence"],
            "subtopics": [],
        }
        for s in sections
    ]
