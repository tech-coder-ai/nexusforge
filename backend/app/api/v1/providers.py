"""Provider CRUD + connectivity test + pipeline configuration."""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require
from app.core.exceptions import NotFoundError
from app.core.security import Permission, decrypt_secret, encrypt_secret
from app.database import get_db
from app.models import User
from app.providers import create_provider
from app.repositories import AuditRepository, PipelineRepository, ProviderRepository
from app.schemas import (PipelineOut, PipelineUpdate, ProviderCreate, ProviderOut,
                         ProviderTestRequest, ProviderTestResult, ProviderUpdate)

router = APIRouter()


def _to_out(p) -> ProviderOut:
    return ProviderOut(
        id=p.id, name=p.name, provider_type=p.provider_type, base_url=p.base_url,
        models=p.models or [], is_active=p.is_active, created_at=p.created_at,
        has_api_key=bool(p.api_key_encrypted),
    )


@router.get("", response_model=list[ProviderOut])
async def list_providers(user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    return [_to_out(p) for p in await ProviderRepository(db).list_for_user(user.id)]


@router.post("", response_model=ProviderOut, status_code=201)
async def create_provider_record(body: ProviderCreate,
                                 user: User = Depends(require(Permission.PROVIDER_MANAGE)),
                                 db: AsyncSession = Depends(get_db)):
    provider = await ProviderRepository(db).create(
        user_id=user.id, name=body.name, provider_type=body.provider_type,
        base_url=body.base_url, models=body.models,
        api_key_encrypted=encrypt_secret(body.api_key) if body.api_key else None,
    )
    await AuditRepository(db).record("create", "provider", user_id=user.id, resource_id=provider.id)
    return _to_out(provider)


@router.put("/{provider_id}", response_model=ProviderOut)
async def update_provider(provider_id: str, body: ProviderUpdate,
                          user: User = Depends(require(Permission.PROVIDER_MANAGE)),
                          db: AsyncSession = Depends(get_db)):
    repo = ProviderRepository(db)
    provider = await repo.get(provider_id)
    if provider is None or provider.user_id != user.id:
        raise NotFoundError("Provider not found")
    data = body.model_dump(exclude_unset=True)
    if "api_key" in data:
        key = data.pop("api_key")
        if key:
            provider.api_key_encrypted = encrypt_secret(key)
    provider = await repo.update(provider, **data)
    await AuditRepository(db).record("update", "provider", user_id=user.id, resource_id=provider_id)
    return _to_out(provider)


@router.delete("/{provider_id}", status_code=204)
async def delete_provider(provider_id: str,
                          user: User = Depends(require(Permission.PROVIDER_MANAGE)),
                          db: AsyncSession = Depends(get_db)):
    repo = ProviderRepository(db)
    provider = await repo.get(provider_id)
    if provider is None or provider.user_id != user.id:
        raise NotFoundError("Provider not found")
    await repo.delete(provider)
    await AuditRepository(db).record("delete", "provider", user_id=user.id, resource_id=provider_id)


@router.post("/test", response_model=ProviderTestResult)
async def test_provider_config(body: ProviderTestRequest,
                               user: User = Depends(get_current_user)):
    try:
        provider = create_provider(body.provider_type, api_key=body.api_key, base_url=body.base_url)
        start = time.perf_counter()
        ok = await provider.health_check()
        latency = round((time.perf_counter() - start) * 1000, 1)
        return ProviderTestResult(success=ok,
                                  message="Connected" if ok else "Connection failed",
                                  latency_ms=latency)
    except Exception as e:
        return ProviderTestResult(success=False, message=str(e)[:200])


@router.post("/{provider_id}/test", response_model=ProviderTestResult)
async def test_saved_provider(provider_id: str,
                              user: User = Depends(get_current_user),
                              db: AsyncSession = Depends(get_db)):
    record = await ProviderRepository(db).get(provider_id)
    if record is None or record.user_id != user.id:
        raise NotFoundError("Provider not found")
    api_key = decrypt_secret(record.api_key_encrypted) if record.api_key_encrypted else None
    try:
        provider = create_provider(record.provider_type, api_key=api_key, base_url=record.base_url)
        start = time.perf_counter()
        ok = await provider.health_check()
        latency = round((time.perf_counter() - start) * 1000, 1)
        return ProviderTestResult(success=ok,
                                  message="Connected" if ok else "Connection failed",
                                  latency_ms=latency)
    except Exception as e:
        return ProviderTestResult(success=False, message=str(e)[:200])


@router.get("/pipeline/default", response_model=PipelineOut)
async def get_pipeline(user: User = Depends(get_current_user),
                       db: AsyncSession = Depends(get_db)):
    return await PipelineRepository(db).get_or_create_default(user.id)


@router.put("/pipeline/default", response_model=PipelineOut)
async def update_pipeline(body: PipelineUpdate,
                          user: User = Depends(require(Permission.PROVIDER_MANAGE)),
                          db: AsyncSession = Depends(get_db)):
    repo = PipelineRepository(db)
    pipeline = await repo.get_or_create_default(user.id)
    data = {k: v for k, v in body.model_dump().items()}
    for key, value in data.items():
        setattr(pipeline, key, value)
    await db.commit()
    await db.refresh(pipeline)
    await AuditRepository(db).record("update", "pipeline", user_id=user.id, resource_id=pipeline.id)
    return pipeline
