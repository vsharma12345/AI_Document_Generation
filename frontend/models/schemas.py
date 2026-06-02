from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


class Message(BaseModel):
    role: MessageRole
    content: str


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    prompt: str


class DocumentSection(BaseModel):
    title: str
    content: str = ""
    level: int = 1
    index: int = 0


class ChatSession(BaseModel):
    session_id: str
    messages: List[Message] = Field(default_factory=list)
    document_content: str = ""
    document_outline: List[dict] = Field(default_factory=list)
    document_ready: bool = False

    class Config:
        arbitrary_types_allowed = True

    def add_message(self, role: MessageRole, content: str):
        self.messages.append(Message(role=role, content=content))

    def get_history_text(self, max_turns: int = 6) -> str:
        recent = self.messages[-max_turns * 2:]
        return "\n".join(f"{m.role.value}: {m.content}" for m in recent)
