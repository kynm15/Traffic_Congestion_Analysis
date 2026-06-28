from typing import Optional
from pydantic import BaseModel
from langchain.messages import HumanMessage, AIMessage, SystemMessage

class SimpleChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

class SimpleChatResponse(BaseModel):
    response: str
    session_id: str
    data: Optional[list] = None
    data_url: Optional[str] = None
    csv_url: Optional[str] = None