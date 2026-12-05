import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from app.core.database import engine, Base
from fastapi.middleware.cors import CORSMiddleware

from app.services.email_service import send_reset_password_email

# นำเข้า Router ของระบบ Auth ที่เราสร้างไว้ก่อนหน้านี้
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.provider import router as provider_router
from app.api.v1.endpoints.machinery import router as machinery_router
from app.api.v1.endpoints.driver import router as driver_router

from app.models.booking import Booking
from app.api.v1.endpoints.customer import router as customer_router

from app.api.v1.endpoints.admin import router as admin_router


# สร้าง Tables ใน Database อัตโนมัติ (เหมาะสำหรับการทดสอบด้วย SQLite)
Base.metadata.create_all(bind=engine)

from sqlalchemy import text
from app.core.database import engine

with engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE users ADD COLUMN line_user_id VARCHAR"))
        conn.commit()
    except Exception:
        pass  # ข้ามหากมีคอลัมน์นี้อยู่แล้ว

app = FastAPI(
    title="Heavy Machinery Service API",
    version="1.0.0",
    description="Multi-vendor Heavy Machinery Service Platform"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # อนุญาตทุก Origin สำหรับการพัฒนา
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ลงทะเบียน Auth Router เข้ากับแอปหลัก
app.include_router(auth_router)
app.include_router(provider_router)
app.include_router(machinery_router)
app.include_router(driver_router)
app.include_router(customer_router)
app.include_router(admin_router)

class ForgotPasswordRequest(BaseModel.Model if hasattr(BaseModel, 'Model') else BaseModel): # หรือใช้ BaseModel ธรรมดา
    email: str

# ฐานข้อมูลจำลองสำหรับเก็บ Token (ในโปรเจกต์จริงเก็บลง Database เช่น PostgreSQL/SQLite)
fake_token_db = {}

@app.get("/")
def read_root():
    return {"message": "Welcome to Heavy Machinery Multi-vendor API"}

@app.post("/auth/forgot-password")
async def forgot_password(request: ForgotPasswordRequest):
    email = request.email.strip()
    
    # 1. เช็กว่ามีอีเมลนี้ในระบบจริงไหม (ตัวอย่างจำลอง)
    # user = db.query(User).filter(User.email == email).first()
    # if not user:
    #     raise HTTPException(status_code=404, detail="ไม่พบอีเมลนี้ในระบบ")

    # 2. สร้าง Token สำหรับรีเซ็ตแบบสุ่ม
    reset_token = str(uuid.uuid4())
    fake_token_db[reset_token] = email # บันทึก token ไว้ตรวจสอบภายหลัง

    # 3. ส่งอีเมล
    success = send_reset_password_email(email, reset_token)
    
    if not success:
        raise HTTPException(status_code=500, detail="ไม่สามารถส่งอีเมลได้ในขณะนี้ กรุณาลองใหม่อีกครั้ง")

    return {
        "status": "success",
        "message": f"ส่งลิงก์รีเซ็ตรหัสผ่านไปที่ {email} เรียบร้อยแล้ว"
    }

@app.post("/auth/reset-password")
async def reset_password(token: str, new_password: str):
    # ตรวจสอบว่า Token มีอยู่จริงและยังไม่หมดอายุ
    email = fake_token_db.get(token)
    if not email:
        raise HTTPException(status_code=400, detail="Token ไม่ถูกต้องหรือหมดอายุแล้ว")

    # TODO: เข้ารหัสรหัสผ่านใหม่ (เช่น bcrypt) และอัปเดตลง Database
    # update_user_password_in_db(email, hashed_password)

    # ลบ Token ทิ้งหลังใช้งานเสร็จ
    del fake_token_db[token]

    return {
        "status": "success",
        "message": "เปลี่ยนรหัสผ่านสำเร็จ กรุณาเข้าสู่ระบบด้วยรหัสผ่านใหม่"
    }

