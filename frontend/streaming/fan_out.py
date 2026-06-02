"""
asyncio.Queue fan-out: one producer pushes events; two independent
consumers (SSE streamer + docx builder) each get every event.
"""

import asyncio
import json
from typing import Optional


class FanOut:
    """Broadcast events to SSE queue and docx-builder queue in parallel."""

    def __init__(self):
        self.sse_queue: asyncio.Queue[Optional[str]] = asyncio.Queue()
        self.docx_queue: asyncio.Queue[Optional[dict]] = asyncio.Queue()

    async def emit(self, event: dict):
        """Send an event to both consumers."""
        await self.sse_queue.put(json.dumps(event))
        await self.docx_queue.put(event)

    async def close(self):
        """Signal both consumers that the stream is finished."""
        await self.sse_queue.put(None)
        await self.docx_queue.put(None)

    async def error(self, message: str):
        await self.emit({"type": "error", "message": message})
        await self.close()
