from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.preferences import JournalTypeFilter


class ImportPreferences(BaseModel):
    bottom_tab_ids: list[str] | None = Field(default=None, min_length=3, max_length=5)
    journal_type_filters: list[JournalTypeFilter] | None = None


class ImportPayload(BaseModel):
    water_entries: list[dict] = Field(default_factory=list)
    todos: list[dict] = Field(default_factory=list)
    crochet_projects: list[dict] = Field(default_factory=list)
    journal_records: list[dict] = Field(default_factory=list)
    preferences: ImportPreferences | None = None


class ImportLocalRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)
    payload: ImportPayload


class ImportLocalResponse(BaseModel):
    imported: int
    skipped: int
