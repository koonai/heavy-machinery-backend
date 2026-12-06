import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from app.core.database import engine, Base
from app.services.email_service import send_reset_password_email

# นำเข้า Router ของระบบทั้งหมด
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.provider import router as provider_router
from app.api.v1.endpoints.machinery import router as machinery_router
from app.api.v1.endpoints.driver import router as driver_router
from app.api.v1.endpoints.customer import router as customer_router
from app.api.v1.endpoints.admin import router as admin_router

# นำเข้า Models ทั้งหมด เพื่อให้ Base.metadata.create_all สร้างตารางครบทุกตารางใน Neon
from app.models import user, provider, machinery, booking, incident

import pkgutil, importlib, app.models

# บรรทัดนี้จะช่วยโหลดไฟล์โมเดลทุกไฟล์ในโฟลเดอร์ app/models/ ให้อัตโนมัติ ไม่ตกหล่นแม้แต่ตารางเดียว!
for _, module_name, _ in pkgutil.iter_modules(app.models.__path__):
    importlib.import_module(f"app.models.{module_name}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # สร้างตารางทั้งหมดแบบ Async ตอนเริ่มต้นเซิร์ฟเวอร์
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        try:
            await conn.execute(text("ALTER TABLE users ADD COLUMN line_user_id VARCHAR"))
        except Exception:
            pass  # ข้ามหากมีคอลัมน์นี้อยู่แล้ว
    yield


app = FastAPI(
    title="Heavy Machinery Service API",
    version="1.0.0",
    description="Multi-vendor Heavy Machinery Service Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # อนุญาตทุก Origin สำหรับการพัฒนา
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ลงทะเบียน Router ทั้งหมดเข้ากับแอปหลัก
app.include_router(auth_router)
app.include_router(provider_router)
app.include_router(machinery_router)
app.include_router(driver_router)
app.include_router(customer_router)
app.include_router(admin_router)


class ForgotPasswordRequest(BaseModel):
    email: str


# ฐานข้อมูลจำลองสำหรับเก็บ Token
fake_token_db = {}


@app.get("/")
def read_root():
    return {"message": "Welcome to Heavy Machinery Multi-vendor API"}


@app.post("/auth/forgot-password")
async def forgot_password(request: ForgotPasswordRequest):
    email = request.email.strip()
    reset_token = str(uuid.uuid4())
    fake_token_db[reset_token] = email

    success = send_reset_password_email(email, reset_token)
    if not success:
        raise HTTPException(
            status_code=500, detail="ไม่สามารถส่งอีเมลได้ในขณะนี้ กรุณาลองใหม่อีกครั้ง"
        )

    return {
        "status": "success",
        "message": f"ส่งลิงก์รีเซ็ตรหัสผ่านไปที่ {email} เรียบร้อยแล้ว",
    }


@app.post("/auth/reset-password")
async def reset_password(token: str, new_password: str):
    email = fake_token_db.get(token)
    if not email:
        raise HTTPException(status_code=400, detail="Token ไม่ถูกต้องหรือหมดอายุแล้ว")

    del fake_token_db[token]
    return {
        "status": "success",
        "message": "เปลี่ยนรหัสผ่านสำเร็จ กรุณาเข้าสู่ระบบด้วยรหัสผ่านใหม่",
    }
