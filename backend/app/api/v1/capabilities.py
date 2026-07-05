"""Capability listing, toggling, and hot-reload."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require
from app.core.exceptions import NotFoundError
from app.core.security import Permission
from app.database import get_db
from app.models import User
from app.repositories import AuditRepository, CapabilityRepository
from app.schemas import CapabilityOut, CapabilityUpdate
from app.services.capability_registry import registry

router = APIRouter()


async def _sync_registry_to_db(db: AsyncSession) -> None:
    """Manifest registry is source of truth for definitions; DB stores toggles."""
    repo = CapabilityRepository(db)
    for m in registry.all():
        existing = await repo.get(m.id)
        if existing:
            await repo.update(existing, name=m.name, version=m.version, author=m.author,
                              description=m.description, category=m.category,
                              icon=m.icon, tools=m.tools, is_builtin=m.is_builtin)
        else:
            await repo.create(id=m.id, name=m.name, version=m.version, author=m.author,
                              description=m.description, category=m.category, icon=m.icon,
                              tools=m.tools, config=m.config, is_active=True,
                              is_builtin=m.is_builtin)


@router.get("", response_model=list[CapabilityOut])
async def list_capabilities(user: User = Depends(get_current_user),
                            db: AsyncSession = Depends(get_db)):
    await _sync_registry_to_db(db)
    return await CapabilityRepository(db).list_all()


@router.put("/{cap_id}", response_model=CapabilityOut)
async def update_capability(cap_id: str, body: CapabilityUpdate,
                            user: User = Depends(require(Permission.CAPABILITY_MANAGE)),
                            db: AsyncSession = Depends(get_db)):
    repo = CapabilityRepository(db)
    cap = await repo.get(cap_id)
    if cap is None:
        raise NotFoundError("Capability not found")
    cap = await repo.update(cap, **body.model_dump(exclude_unset=True))
    await AuditRepository(db).record("update", "capability", user_id=user.id, resource_id=cap_id)
    return cap


@router.post("/reload")
async def hot_reload(user: User = Depends(require(Permission.CAPABILITY_MANAGE)),
                     db: AsyncSession = Depends(get_db)):
    new_count = registry.reload()
    await _sync_registry_to_db(db)
    await AuditRepository(db).record("reload", "capability", user_id=user.id)
    return {"reloaded": True, "total": len(registry.all()), "new": new_count}
