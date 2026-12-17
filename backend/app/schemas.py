from pydantic import BaseModel, Field
from typing import Literal

class ProspectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    company: str = Field(min_length=2, max_length=160)
    role: str = "Decision Maker"
    email: str = ""
    deal_value: float = Field(default=0, ge=0)

class InteractionCreate(BaseModel):
    notes: str = Field(min_length=5)
    objection: str = ""
    next_step: str = ""

class OutcomeCreate(BaseModel):
    outcome: Literal["won", "lost"]
    strategy_used: str = Field(min_length=3)
    notes: str = ""

class AIRequest(BaseModel):
    extra_context: str = ""
