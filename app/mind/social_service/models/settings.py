"""Memory settings: roster size, layer budgets (tokens), self-care, the diary and auto-saving."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["MemorySettings"]


class MemorySettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    roster_size: int = Field(default=25, ge=0, le=200)
    soul_budget: int = Field(default=2000, ge=200, le=8000)  # shown only; never cut
    people_budget: int = Field(default=1000, ge=0, le=8000)
    memory_budget: int = Field(default=2500, ge=0, le=20000)
    recent_budget: int = Field(default=800, ge=0, le=4000)
    todo_budget: int = Field(default=400, ge=0, le=4000)
    selfcare_threshold: int = Field(default=90, ge=50, le=100)  # percent of memory_budget
    nightly_hour: int = Field(default=3, ge=0, le=23)  # local hour for the nightly diary
    today_note: bool = True  # "Today so far" lines at the top of layer 8 (no model call)
    daytime_diary: bool = True  # write diary entries during the day, not only at night
    diary_every_messages: int = Field(default=40, ge=10, le=1000)  # new messages in a chat
    diary_every_hours: int = Field(default=2, ge=1, le=24)  # or this long with some activity
    auto_memory: bool = True  # save lasting facts from conversations that went quiet
    memory_quiet_minutes: int = Field(default=15, ge=5, le=720)
    memory_min_messages: int = Field(default=6, ge=2, le=200)  # people's messages to bother

    def budgets(self) -> dict[str, int]:
        return {
            "soul": self.soul_budget,
            "people": self.people_budget,
            "memories": self.memory_budget,
            "recently": self.recent_budget,
            "todo": self.todo_budget,
        }
