from pydantic import BaseModel, Field

class QuesyionGenerationRequest(BaseModel):
    target_role: str = Field(min_length=1, max_length=150)
    adaptive:bool=False