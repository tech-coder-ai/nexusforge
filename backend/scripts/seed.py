"""
Seed demo data — run once for demos/onboarding:
    python -m scripts.seed
"""
import asyncio

from app.core.security import hash_password
from app.database import SessionLocal, init_db
from app.models import Message, Session, User
from app.repositories import UserRepository


async def main():
    await init_db()
    async with SessionLocal() as db:
        users = UserRepository(db)
        demo = await users.get_by_username("demo")
        if demo is None:
            demo = await users.create(
                username="demo", email="demo@nexusforge.local",
                password_hash=hash_password("DemoUser123"), role="developer",
            )
            print("Created user demo / DemoUser123")

        session = Session(user_id=demo.id, title="Welcome to NexusForge",
                          tags=["demo"], message_count=2)
        db.add(session)
        await db.flush()
        db.add(Message(session_id=session.id, role="user",
                       content="What can you help me with?"))
        db.add(Message(session_id=session.id, role="assistant",
                       content="I can read and edit code in your workspace, run shell commands "
                               "(with your approval), inspect git history, fetch web pages, and more. "
                               "Configure an LLM provider in Settings to get started."))
        await db.commit()
        print(f"Created demo session {session.id}")


if __name__ == "__main__":
    asyncio.run(main())
