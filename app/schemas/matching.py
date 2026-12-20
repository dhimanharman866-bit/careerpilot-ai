from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Posting(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=1, max_length=15000)


class ParseRequest(Posting):
    consent_to_groq: bool = False


class Requirements(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Term | None = None
    seniority: Term | None = None
    required: list[Term] = Field(default_factory=list, max_length=100)
    preferred: list[Term] = Field(default_factory=list, max_length=100)
    experience: list[Term] = Field(default_factory=list, max_length=10)
    responsibilities: list[Term] = Field(default_factory=list, max_length=30)
    education: list[Term] = Field(default_factory=list, max_length=10)


class MatchRequest(Posting):
    requirements: Requirements
