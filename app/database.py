#
from sqlalchemy.ext.asyncio import (
    create_async_engine, #create asynchronous Database_Engine
    async_sessionmaker,
    AsyncSession
)
from pydantic_settings import BaseSettings ,SettingsConfigDict
from sqlalchemy.orm import declarative_base
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent





#Read database url from .ev file
class Setting(BaseSettings):
    DATABASE_URL :str

    # tell pydantic .env is located 
    model_config = SettingsConfigDict(
        env_file =BASE_DIR / ".env",
        env_file_encoding ="utf-8",
        extra="ignore"

     
    )   

setting = Setting()        

#create database engine
engine =create_async_engine(
    setting.DATABASE_URL,
    echo=False,
    pool_pre_ping =True
)

#sessionfactory
SessionLocal = async_sessionmaker(
    bind=engine,
    autoflush=False,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()

#database dependency
async def get_db():
    async with SessionLocal() as db:
        try:
            yield db 
        except Exception:
            await db.rollback()
            raise