"""
DocumentCrew — orchestrates the full agent pipeline.
Runs CrewAI agents in a thread-pool (they are synchronous) while the
WriterAgent streams tokens directly via AsyncOpenAI.

Fan-out: every event goes to both sse_queue and docx_queue so that
the SSE consumer and the docx builder run in parallel (asyncio.gather).
"""

import asyncio
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from models.schemas import ChatSession, MessageRole
from streaming.fan_out import FanOut
from docx_builder.builder import docx_consumer
from utils.llm_config import get_async_client, LLM_MODEL

import agents.context_agent as context_agent
import agents.research_agent as research_agent
import agents.writer_agent as writer_agent
import agents.editor_agent as editor_agent
import agents.formatter_agent as formatter_agent
import agents.refinement_agent as refinement_agent


_thread_pool = ThreadPoolExecutor(max_workers=4)


async def _run_sync(fn, *args):
    """Execute a synchronous (CrewAI) function in the thread pool."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_thread_pool, fn, *args)


class DocumentCrew:
    def __init__(self, session: ChatSession, output_dir: Path):
        self.session = session
        self.output_dir = output_dir

    async def run(self, prompt: str, fan_out: FanOut, output_path: Path):
        """
        Entry point called by main.py.  Runs the full pipeline and
        closes the fan_out when done (or on error).
        """
        try:
            await self._pipeline(prompt, fan_out, output_path)
        except Exception as exc:
            await fan_out.error(f"Pipeline error: {exc}")
        finally:
            # Always close so consumers don't hang
            await fan_out.close()

    # ── pipeline ──────────────────────────────────────────────────────────

    async def _pipeline(self, prompt: str, fan_out: FanOut, output_path: Path):
        session = self.session
        session.add_message(MessageRole.USER, prompt)

        # Analyse intent silently — no UI event yet, so chat replies show no agent chrome
        context = await _run_sync(
            context_agent.analyze,
            prompt,
            session.get_history_text(),
            bool(session.document_content),
        )

        intent = context.get("intent", "new_doc")

        # ── Routing ───────────────────────────────────────────────────────
        if intent == "chat":
            await self._chat_flow(prompt, fan_out)
            return

        # Document flows: now surface the agent pipeline UI
        await fan_out.emit({
            "type": "agent_status",
            "agent": "ContextAgent",
            "message": "Request analyzed",
        })
        await fan_out.emit({
            "type": "context_ready",
            "intent": context.get("intent"),
            "topic": context.get("topic"),
            "tone": context.get("tone"),
            "target_pages": context.get("target_pages", 40),
        })

        if intent == "refinement" and session.document_content:
            await self._refinement_flow(context, fan_out, output_path)
        else:
            await self._new_document_flow(context, fan_out, output_path)

    # ── chat flow ─────────────────────────────────────────────────────────

    async def _chat_flow(self, prompt: str, fan_out: FanOut):
        """Stream a plain conversational reply — skips the entire doc pipeline."""
        client = get_async_client()
        try:
            stream = await client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a helpful AI assistant. "
                            "Respond conversationally and concisely. "
                            "Only offer to generate a document if the user explicitly requests one."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                stream=True,
                max_tokens=512,
                temperature=0.7,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    await fan_out.emit({"type": "token", "content": delta.content})
        except Exception as exc:
            await fan_out.emit({"type": "token", "content": f"Sorry, I ran into an error: {exc}"})

        self.session.add_message(MessageRole.ASSISTANT, "chat")
        await fan_out.emit({"type": "complete", "message": "Done"})

    # ── new document flow ─────────────────────────────────────────────────

    async def _new_document_flow(self, context: dict, fan_out: FanOut, output_path: Path):
        topic = context["topic"]
        tone = context.get("tone", "formal")
        target_pages = int(context.get("target_pages", 40))

        # ── 2. Research Agent ─────────────────────────────────────────────
        await fan_out.emit({
            "type": "agent_status",
            "agent": "ResearchAgent",
            "message": "Creating document outline...",
        })

        outline = await _run_sync(
            research_agent.create_outline, topic, tone, target_pages
        )

        self.session.document_outline = outline

        await fan_out.emit({"type": "outline", "sections": [s.get("title") for s in outline]})

        # ── 3. Writer Agent (streaming) ───────────────────────────────────
        await fan_out.emit({
            "type": "agent_status",
            "agent": "WriterAgent",
            "message": "Writing document...",
        })

        written_content = await writer_agent.write_document(
            outline=outline,
            topic=topic,
            tone=tone,
            fan_out=fan_out,
        )

        # ── 4. Editor Agent ───────────────────────────────────────────────
        await fan_out.emit({
            "type": "agent_status",
            "agent": "EditorAgent",
            "message": "Polishing the document...",
        })

        edited_content = await _run_sync(editor_agent.edit_document, written_content, tone)

        # ── 5. Formatter Agent ────────────────────────────────────────────
        await fan_out.emit({
            "type": "agent_status",
            "agent": "FormatterAgent",
            "message": "Adding structure and table of contents...",
        })

        final_content = await _run_sync(
            formatter_agent.format_document, edited_content, topic, outline
        )

        self.session.document_content = final_content
        self.session.document_ready = True
        self.session.add_message(MessageRole.ASSISTANT, f"Document generated: {topic}")

        await fan_out.emit({
            "type": "complete",
            "download_url": f"/api/download/{self.session.session_id}",
            "message": "Document is ready!",
        })

    # ── refinement flow ───────────────────────────────────────────────────

    async def _refinement_flow(self, context: dict, fan_out: FanOut, output_path: Path):
        instruction = context.get("refinement_instruction", context.get("topic", ""))
        topic = context["topic"]

        await fan_out.emit({
            "type": "agent_status",
            "agent": "RefinementAgent",
            "message": "Refining document...",
        })

        refined_content = await refinement_agent.refine_document(
            instruction=instruction,
            current_content=self.session.document_content,
            outline=self.session.document_outline,
            topic=topic,
            fan_out=fan_out,
        )

        # Quick editor pass on refined sections
        await fan_out.emit({
            "type": "agent_status",
            "agent": "EditorAgent",
            "message": "Finalising edits...",
        })

        final_content = await _run_sync(
            editor_agent.edit_document, refined_content, context.get("tone", "formal")
        )

        self.session.document_content = final_content
        self.session.add_message(MessageRole.ASSISTANT, f"Document refined: {instruction[:80]}")

        await fan_out.emit({
            "type": "complete",
            "download_url": f"/api/download/{self.session.session_id}",
            "message": "Document refined and ready!",
        })
