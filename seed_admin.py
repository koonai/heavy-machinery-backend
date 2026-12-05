import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.future import select

# 📌 นำเข้า Base และ Model ของคุณ (ปรับพาธตามโปรเจกต์จริง)
# ตัวอย่างเช่น: from app.core.database import Base 
# หรือถ้ารวมอยู่ในโมเดล: from app.models.user import Base, User, UserRole

from app.core.database import Base  # หรือไฟล์ที่ประกาศ Base declarative
from app.core.security import get_password_hash

from app.models.user import User, UserRole
from app.models.provider import Provider
from app.models.machinery import Machinery

DATABASE_URL = "sqlite+aiosqlite:///./test.db"  # ใช้ชื่อไฟล์ db ตามที่โปรเจกต์คุณเรียกใช้
engine = create_async_engine(DATABASE_URL, echo=True)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

async def init_db_and_seed():
    # 📌 1. สร้างตารางทั้งหมดในฐานข้อมูลก่อน (ถ้ายังไม่มี)
    async with engine.begin() as conn:
        print("🔨 กำลังสร้างตารางในฐานข้อมูล...")
        await conn.run_sync(Base.metadata.create_all)
    
    # 📌 2. ดำเนินการเพิ่ม/อัปเดตบัญชี Admin
    async with AsyncSessionLocal() as db:
        admin_email = "admin@machinery.com"
        new_password = "admin123"
        
        try:
            result = await db.execute(select(User).where(User.email == admin_email))
            admin_user = result.scalar_one_or_none()
            
            hashed_pw = get_password_hash(new_password)
            
            if admin_user:
                admin_user.hashed_password = hashed_pw
                admin_user.role = UserRole.PLATFORM_ADMIN
                print("🔄 อัปเดตรหัสผ่านและสิทธิ์แอดมินเรียบร้อย!")
            else:
                admin_user = User(
                    email=admin_email,
                    hashed_password=hashed_pw,
                    full_name="Administrator",
                    phone="0812345678",
                    role=UserRole.PLATFORM_ADMIN,
                )
                db.add(admin_user)
                print("✨ สร้างบัญชีแอดมินใหม่สำเร็จ!")
                
            await db.commit()
            print(f"\n🔑 ข้อมูลสำหรับล็อกอิน:\n- Email: {admin_email}\n- Password: {new_password}")
            
        except Exception as e:
            await db.rollback()
            print(f"❌ เกิดข้อผิดพลาด: {e}")

if __name__ == "__main__":
    asyncio.run(init_db_and_seed())