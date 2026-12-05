import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base

# ดึง URL จาก Environment Variable (ถ้าไม่มีให้ใช้ SQLite ในเครื่อง)
RAW_DB_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./test.db")

connect_args = {}

if RAW_DB_URL.startswith("postgres://") or RAW_DB_URL.startswith("postgresql://"):
    # แปลงเป็น postgresql+asyncpg:// สำหรับ Async SQLAlchemy
    clean_url = RAW_DB_URL.replace("postgres://", "postgresql+asyncpg://", 1)
    clean_url = clean_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    
    # ตัด query parameters ท้ายลิงก์ (เช่น ?sslmode=require) ออกแล้วใช้ ssl="require" แทน
    if "?" in clean_url:
        clean_url = clean_url.split("?")[0]
    connect_args = {"ssl": "require", "statement_cache_size": 0}
    DATABASE_URL = clean_url
else:
    DATABASE_URL = RAW_DB_URL
    if DATABASE_URL.startswith("sqlite"):
        connect_args = {"check_same_thread": False}

engine = create_async_engine(DATABASE_URL, connect_args=connect_args, echo=False)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
