import asyncio, json
from app.config import DATA_DIR
from app.db import Base, Session, engine
from app.models import Dish, Restaurant

def load(name):
    return json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))

async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with Session() as s:
        for model, name in ((Restaurant, "restaurants"), (Dish, "dishes")):
            for row in load(name):
                await s.merge(model(**row))  # safe to re-run
            await s.flush()
        await s.commit()

async def main():
    await seed()
    await engine.dispose()
    print("seeded")

if __name__ == "__main__":
    asyncio.run(main())
