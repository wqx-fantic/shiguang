from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    env: str


class ReadyResponse(BaseModel):
    status: str
    postgres: str
    redis: str


class MessageResponse(BaseModel):
    message: str = Field(examples=["pong"])
