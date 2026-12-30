# app/modules/search/schemas.py
from pydantic import BaseModel, Field


class SearchItem(BaseModel):
    kind: str
    id: str
    title: str
    subtitle: str | None = None
    url: str


class SearchResponse(BaseModel):
    query: str
    items: list[SearchItem] = Field(default_factory=list)
