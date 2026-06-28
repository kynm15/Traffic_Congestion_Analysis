from datetime import datetime
from typing import List
from uuid import uuid4

from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

class ChatMessage(BaseModel):
    """
    Model representing a single message in the chat history, suitable for persistence.
    """
    session_id: str = Field(..., description="Unique identifier for the chat session")
    message_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique identifier for the message")
    type: str = Field(..., description="Type of the message: human, ai, system")
    content: str = Field(..., description="The textual content of the message")
    created_at: datetime = Field(default_factory=datetime.now, description="Timestamp when the message was created")

    def to_langchain_object(self) -> BaseMessage:
        """Converts this model to a LangChain message object."""
        if self.type == "human":
            return HumanMessage(content=self.content)
        elif self.type == "ai":
            return AIMessage(content=self.content)
        elif self.type == "system":
            return SystemMessage(content=self.content)
        else:
            raise ValueError(f"Unsupported message type: {self.type}")

    @classmethod
    def from_langchain_object(cls, message: BaseMessage, session_id: str) -> "ChatMessage":
        """Creates a ChatMessage model from a LangChain message object."""
        msg_type = "unknown"
        if isinstance(message, HumanMessage):
            msg_type = "human"
        elif isinstance(message, AIMessage):
            msg_type = "ai"
        elif isinstance(message, SystemMessage):
            msg_type = "system"
        else:
             # Try to get type attribute, default to human if unknown (safe fallback for this app)
             msg_type = getattr(message, "type", "human")
        
        return cls(
            session_id=session_id,
            type=msg_type,
            content=str(message.content)
        )

class ChatHistory(BaseModel):
    """
    Model representing a collection of messages for a session.
    """
    session_id: str
    messages: List[ChatMessage] = [] 