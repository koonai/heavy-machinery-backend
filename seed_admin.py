import asyncio
import os
from dotenv import load_dotenv
from sqlalchemy.future import select
from sqlalchemy import text 

# โหลดค่าจากไฟล์ .env ในเครื่อง
load_dotenv()

# ดึง Base, engine และ AsyncSessionLocal มาจาก app.core.database โดยตรง
from app.core.database import Base, engine, AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.models.machinery import Machinery

async def init_db_and_seed():
    async with engine.begin() as conn:
        print("🧹 กำลังล้างตารางเก่าทั้งหมด...")
        #await conn.execute(text("DROP SCHEMA public CASCADE;"))
        #await conn.execute(text("CREATE SCHEMA public;"))
        print("🔨 กำลังสร้างตารางใหม่...")
        await conn.run_sync(Base.metadata.create_all)
    
    # 2. ดำเนินการเพิ่ม/อัปเดตบัญชี Admin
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
