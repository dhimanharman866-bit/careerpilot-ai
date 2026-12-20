from pydantic import BaseModel, Field

class AnswerSubmissionRequest(BaseModel):
    question_id:int
    answer: str = Field(min_length=1, max_length=12000)