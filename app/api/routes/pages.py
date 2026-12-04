"""HTML pages of the admin console. Each page is a shell; data comes from the JSON API."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

__all__ = ["PAGES", "router", "templates"]

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "web" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# path → (template, nav key, title)
PAGES: dict[str, tuple[str, str, str]] = {
    "/": ("overview.html", "overview", "Overview"),
    "/chats": ("chats.html", "chats", "Chats"),
    "/search": ("search.html", "search", "Search"),
    "/analytics": ("analytics.html", "analytics", "Analytics"),
    "/prompts": ("prompts.html", "prompts", "Prompts"),
    "/composer": ("composer.html", "composer", "Prompt composer"),
    "/tools": ("tools.html", "tools", "Tools"),
    "/users": ("users.html", "users", "Users"),
    "/memory": ("memory.html", "memory", "Memory"),
    "/diary": ("diary.html", "diary", "Diary"),
    "/system": ("system.html", "system", "System"),
    "/login": ("login.html", "login", "Log in"),
}

router = APIRouter(tags=["pages"], include_in_schema=False)


def _render(request: Request, path: str, **extra: object) -> HTMLResponse:
    template, nav, title = PAGES[path]
    context = {"request": request, "nav": nav, "title": title, "boot": extra}
    return templates.TemplateResponse(request, template, context)


def _page(path: str):
    async def page(request: Request) -> HTMLResponse:
        return _render(request, path)

    page.__name__ = f"page_{PAGES[path][1]}"
    return page


for _path in PAGES:
    router.add_api_route(_path, _page(_path), methods=["GET"], response_class=HTMLResponse)


@router.get("/chats/{chat_id}", response_class=HTMLResponse)
async def chat_page(request: Request, chat_id: int) -> HTMLResponse:
    return _render(request, "/chats", chat_id=chat_id)


@router.get("/turns/{turn_id}", response_class=HTMLResponse)
async def turn_page(request: Request, turn_id: int) -> HTMLResponse:
    return _render(request, "/chats", turn_id=turn_id)
