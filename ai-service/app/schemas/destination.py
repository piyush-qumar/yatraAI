from typing import List

from pydantic import BaseModel, Field


class DestinationContext(BaseModel):
    name: str
    region: str
    terrain: str
    bestMonths: List[str] = []
    dos: List[str] = []
    donts: List[str] = []


class AISummaryResponse(BaseModel):
    summary: str


class IndexRequest(BaseModel):
    id: str
    text: str
    metadata: dict = {}


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class AskResponse(BaseModel):
    answer: str
    grounded: bool
    sources: List[str] = []
