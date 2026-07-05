"""User administration (admin only)."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require
from app.core.exceptions import ConflictError, NotFoundError, ValidationFailedError
from app.core.security import Permission, hash_password, validate_password_policy
from app.database import get_db
from app.models import User
from app.repositories import AuditRepository, UserRepository
from app.schemas import Page, UserCreate, UserOut, UserUpdate

router = APIRouter()


@router.get("", response_model=Page[UserOut])
async def list_users(skip: int = 0, limit: int = 50,
                     admin: User = Depends(require(Permission.USER_MANAGE)),
                     db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    items = await repo.list(skip=skip, limit=limit, order_by=User.created_at)
    total = await repo.count()
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.post("", response_model=UserOut, status_code=201)
async def create_user(body: UserCreate,
                      admin: User = Depends(require(Permission.USER_MANAGE)),
                      db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    if await repo.get_by_username(body.username):
        raise ConflictError("Username already exists")
    if await repo.get_by_email(body.email):
        raise ConflictError("Email already exists")
    validate_password_policy(body.password)
    user = await repo.create(username=body.username, email=body.email,
                             password_hash=hash_password(body.password), role=body.role)
    await AuditRepository(db).record("create", "user", user_id=admin.id, resource_id=user.id)
    return user


@router.put("/{user_id}", response_model=UserOut)
async def update_user(user_id: str, body: UserUpdate,
                      admin: User = Depends(require(Permission.USER_MANAGE)),
                      db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    user = await repo.get(user_id)
    if user is None:
        raise NotFoundError("User not found")
    if user.id == admin.id and body.is_active is False:
        raise ValidationFailedError("Cannot deactivate your own account")
    user = await repo.update(user, **body.model_dump(exclude_unset=True))
    await AuditRepository(db).record("update", "user", user_id=admin.id, resource_id=user_id)
    return user
