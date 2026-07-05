"""Prompt template CRUD — new feature."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import NotFoundError
from app.database import get_db
from app.models import User
from app.repositories import TemplateRepository
from app.schemas import TemplateCreate, TemplateOut, TemplateUpdate

router = APIRouter()


@router.get("", response_model=list[TemplateOut])
async def list_templates(user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    return await TemplateRepository(db).list_visible(user.id)


@router.post("", response_model=TemplateOut, status_code=201)
async def create_template(body: TemplateCreate, user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    return await TemplateRepository(db).create(user_id=user.id, **body.model_dump())


@router.put("/{template_id}", response_model=TemplateOut)
async def update_template(template_id: str, body: TemplateUpdate,
                          user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    repo = TemplateRepository(db)
    tpl = await repo.get(template_id)
    if tpl is None or tpl.user_id != user.id:
        raise NotFoundError("Template not found")
    return await repo.update(tpl, **body.model_dump(exclude_unset=True))


@router.delete("/{template_id}", status_code=204)
async def delete_template(template_id: str, user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    repo = TemplateRepository(db)
    tpl = await repo.get(template_id)
    if tpl is None or tpl.user_id != user.id:
        raise NotFoundError("Template not found")
    await repo.delete(tpl)
