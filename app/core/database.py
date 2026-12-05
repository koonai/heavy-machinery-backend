import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

RAW_DB_URL = os.getenv("DATABASE_URL", "sqlite:///./test.db")

# 1. เตรียม URL สำหรับ Sync Engine (ใช้ psycopg3 รองรับ Python 3.14)
if RAW_DB_URL.startswith("postgres://") or RAW_DB_URL.startswith("postgresql://"):
    SYNC_DB_URL = RAW_DB_URL.replace("postgres://", "postgresql+psycopg://", 1)
    SYNC_DB_URL = SYNC_DB_URL.replace("postgresql://", "postgresql+psycopg://", 1)
    if "+asyncpg" in SYNC_DB_URL:
        SYNC_DB_URL = SYNC_DB_URL.replace("+asyncpg", "+psycopg")
    # เติม sslmode=require หากยังไม่มี
    if "sslmode=" not in SYNC_DB_URL:
        SYNC_DB_URL += "?sslmode=require" if "?" not in SYNC_DB_URL else "&sslmode=require"
    sync_connect_args = {}
else:
    SYNC_DB_URL = RAW_DB_URL.replace("+aiosqlite", "")
    sync_connect_args = {"check_same_thread": False}


# 2. เตรียม URL สำหรับ Async Engine (ใช้กับ lifespan และ seed_admin.py)
if RAW_DB_URL.startswith("postgres://") or RAW_DB_URL.startswith("postgresql://"):
    ASYNC_DB_URL = RAW_DB_URL.replace("postgres://", "postgresql+asyncpg://", 1)
    ASYNC_DB_URL = ASYNC_DB_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
    if "?" in ASYNC_DB_URL:
        ASYNC_DB_URL = ASYNC_DB_URL.split("?")[0]
    async_connect_args = {"ssl": "require", "statement_cache_size": 0}
else:
    ASYNC_DB_URL = RAW_DB_URL if "+aiosqlite" in RAW_DB_URL else RAW_DB_URL.replace("sqlite://", "sqlite+aiosqlite://", 1)
    async_connect_args = {"check_same_thread": False}

# สร้างทั้ง Sync และ Async Engine
sync_engine = create_engine(SYNC_DB_URL, connect_args=sync_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)

engine = create_async_engine(ASYNC_DB_URL, connect_args=async_connect_args, echo=False)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()

# get_db() ส่ง Session แบบ Sync ให้ Router เดิม (รองรับ db.query() ทั้งระบบ)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# เผื่อไฟล์ไหนเรียกใช้ get_async_db()
async def get_async_db():
    async with AsyncSessionLocal() as session:
        yield session
