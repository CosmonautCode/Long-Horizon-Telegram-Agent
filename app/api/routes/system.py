"""Operations routes: health, stats, logs, backups, retention, audit, users, memory, login."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse

from app.api.dependencies import memory_manager, system_manager, user_manager
from app.api.schemas.chats import DeleteConfirm
from app.api.schemas.console import LoginIn, MemoryIn, RetentionIn, UserPatch
from app.api.schemas.relationships import MemoryAboutIn
from app.api.schemas.social import MarkFalseIn, UnarchiveIn
from app.api.security import COOKIE, session_value, token_matches
from app.foundation.system_service.service import SystemManager
from app.messaging.user_service.service import UserManager
from app.mind.memory_service.service import MemoryManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["system"])


@router.get("/system/health")
async def health(manager: SystemManager = Depends(system_manager)) -> dict[str, Any]:
    return await manager.health()


@router.get("/system/stats")
async def stats(manager: SystemManager = Depends(system_manager)) -> dict[str, Any]:
    return await manager.stats()


@router.post("/system/provider/check")
async def check_provider(manager: SystemManager = Depends(system_manager)) -> dict[str, Any]:
    return (await manager.check_provider()).model_dump()


@router.get("/system/logs")
async def logs(
    level: str = "INFO",
    q: str | None = None,
    after: int = 0,
    manager: SystemManager = Depends(system_manager),
) -> list[dict[str, Any]]:
    return manager.logs(level=level, q=q, after=after)


@router.get("/system/backups")
async def backups(manager: SystemManager = Depends(system_manager)) -> list[dict[str, Any]]:
    return await manager.backups()


@router.post("/system/backups")
async def backup_now(manager: SystemManager = Depends(system_manager)) -> dict[str, str]:
    return {"name": (await manager.backup_now()).name}


@router.get("/system/backups/{name}")
async def download_backup(name: str, manager: SystemManager = Depends(system_manager)):
    path = manager.backup_path(name)
    if path is None:
        raise HTTPException(status_code=404, detail="backup not found")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


@router.post("/system/retention")
async def retention(
    body: RetentionIn, manager: SystemManager = Depends(system_manager)
) -> dict[str, int]:
    return await manager.retention(**body.model_dump())


@router.get("/system/audit")
async def audit(
    limit: int = Query(default=100, ge=1, le=500),
    before_id: int | None = None,
    action: str | None = None,
    manager: SystemManager = Depends(system_manager),
) -> list[dict[str, Any]]:
    return await manager.audit(limit=limit, before_id=before_id, action=action)


@router.get("/users")
async def users(
    q: str | None = None,
    access: str | None = None,
    manager: UserManager = Depends(user_manager),
) -> list[dict[str, Any]]:
    return await manager.list(q=q, access=access)


@router.get("/users/{user_id}")
async def user_detail(user_id: int, manager: UserManager = Depends(user_manager)) -> dict:
    return await manager.detail(user_id)


@router.patch("/users/{user_id}")
async def patch_user(
    user_id: int, body: UserPatch, manager: UserManager = Depends(user_manager)
) -> dict[str, Any]:
    user = await manager.update(user_id, body.model_dump(exclude_unset=True))
    return user.model_dump()


@router.post("/users/{user_id}/delete-data")
async def delete_user_data(
    user_id: int, body: DeleteConfirm, manager: UserManager = Depends(user_manager)
) -> dict[str, int]:
    return await manager.delete_data(user_id, body.confirm)


@router.get("/memory")
async def memories(
    q: str | None = Query(default=None, max_length=300),
    manager: MemoryManager = Depends(memory_manager),
) -> list[dict[str, Any]]:
    return await (manager.search(q) if q else manager.list_recent())


@router.post("/memory")
async def add_memory(body: MemoryIn, manager: MemoryManager = Depends(memory_manager)) -> dict:
    return {"id": await manager.add(body.content)}


@router.put("/memory/{memory_id}/about")
async def tag_memory(
    memory_id: int, body: MemoryAboutIn, manager: MemoryManager = Depends(memory_manager)
) -> dict:
    return {"updated": await manager.set_about(memory_id, body.about_user_id)}


@router.put("/memory/{memory_id}/false")
async def mark_memory_false(
    memory_id: int, body: MarkFalseIn, manager: MemoryManager = Depends(memory_manager)
) -> dict:
    return {"updated": await manager.mark_false(memory_id, body.marked_false)}


@router.post("/memory/unarchive")
async def unarchive_memories(
    body: UnarchiveIn, manager: MemoryManager = Depends(memory_manager)
) -> dict:
    return {"restored": await manager.unarchive(body.ids)}


@router.delete("/memory/{memory_id}")
async def delete_memory(
    memory_id: int, manager: MemoryManager = Depends(memory_manager)
) -> dict[str, bool]:
    return {"deleted": await manager.remove(memory_id)}


@router.post("/auth/login")
async def login(body: LoginIn, request: Request, response: Response) -> dict[str, bool]:
    if not token_matches(body.token, request.app.state.settings.ADMIN_TOKEN):
        raise HTTPException(status_code=401, detail="wrong token")
    response.set_cookie(COOKIE, session_value(body.token), httponly=True, samesite="strict")
    return {"ok": True}


@router.post("/auth/logout")
async def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(COOKIE)
    return {"ok": True}
