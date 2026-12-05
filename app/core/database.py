from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ใช้ SQLite สำหรับการทดสอบ (ไฟล์ test.db จะถูกสร้างในโฟลเดอร์ backend)
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db" 

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False} # เฉพาะ SQLite
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 👇 ประกาศ Base ตรงนี้เพื่อให้ไฟล์อื่นเรียกใช้งานได้
Base = declarative_base()

# ฟังก์ชัน get_db สำหรับ Dependency Injection
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()