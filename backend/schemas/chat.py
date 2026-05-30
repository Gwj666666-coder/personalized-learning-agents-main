from pydantic import BaseModel


class ChatRequest(BaseModel):
    user_id: str
    message: str
    history: list[dict] | None = None


class ChatResponse(BaseModel):
    agent_name: str
    content: str
    resource_type: str | None = None
