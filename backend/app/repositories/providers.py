"""Provider and pipeline repositories."""
from __future__ import annotations

from sqlalchemy import select

from app.models import ModelPipeline, Provider
from app.repositories.base import BaseRepository


class ProviderRepository(BaseRepository[Provider]):
    model = Provider

    async def list_for_user(self, user_id: str):
        stmt = select(Provider).where(Provider.user_id == user_id).order_by(Provider.created_at)
        return (await self.db.execute(stmt)).scalars().all()


class PipelineRepository(BaseRepository[ModelPipeline]):
    model = ModelPipeline

    async def get_default(self, user_id: str) -> ModelPipeline | None:
        stmt = select(ModelPipeline).where(
            ModelPipeline.user_id == user_id, ModelPipeline.is_default == True  # noqa: E712
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_or_create_default(self, user_id: str) -> ModelPipeline:
        pipeline = await self.get_default(user_id)
        if pipeline is None:
            pipeline = await self.create(user_id=user_id, name="Default", is_default=True)
        return pipeline
