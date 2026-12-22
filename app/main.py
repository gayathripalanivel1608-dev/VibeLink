from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from .authenticate.auth import router as auth_router
from .search.search_routes import router as search_router    
from .database import Base, engine, get_db
from . import models

from .search.subscription import router as subscription_router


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
app.include_router(search_router)      #Module 2 (search + /subscription/me)
app.include_router(subscription_router) #module  3()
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
