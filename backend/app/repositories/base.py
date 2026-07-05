"""Generic async repository — CRUD building blocks shared by all repositories."""
from __future__ import annotations

from typing import Any, Generic, Sequence, Type, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import Base

M = TypeVar("M", bound=Base)


class BaseRepository(Generic[M]):
    model: Type[M]

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get(self, id_: str) -> M | None:
        return await self.db.get(self.model, id_)

    async def list(self, *filters, skip: int = 0, limit: int = 50,
                   order_by=None) -> Sequence[M]:
        stmt = select(self.model).where(*filters).offset(skip).limit(limit)
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count(self, *filters) -> int:
        stmt = select(func.count()).select_from(self.model).where(*filters)
        return (await self.db.execute(stmt)).scalar_one()

    async def create(self, **data: Any) -> M:
        obj = self.model(**data)
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def update(self, obj: M, **data: Any) -> M:
        for key, value in data.items():
            if value is not None:
                setattr(obj, key, value)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def delete(self, obj: M) -> None:
        await self.db.delete(obj)
        await self.db.commit()
