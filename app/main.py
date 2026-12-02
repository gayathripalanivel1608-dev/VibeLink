from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from .authenticate.auth import router as auth_router
from .database import Base, engine, get_db
from . import models


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        print("Database tables created successfully")
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    title="VibeLink API",
    description="Social Networking and Event Planning Platform",
    version="1.0.0",
    lifespan=lifespan
)

# Register routers AFTER app is created
app.include_router(auth_router)


@app.get("/")
async def home():
    return {"message": "VibeLink Backend Running Successfully"}


@app.get("/db-check")
async def check_database(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {
        "status": "success",
        "message": "PostgreSQL connected successfully"
    }
