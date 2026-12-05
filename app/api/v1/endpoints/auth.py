from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime, timedelta, timezone
import jwt
from jwt.exceptions import PyJWTError as JWTError

from app.core.database import get_db
from app.models.user import User, UserRole
from app.core.security import get_password_hash, verify_password
from app.api.v1.deps import get_current_user
from app.services.auth_service import authenticate_user
from typing import Literal
from fastapi.security import OAuth2PasswordRequestForm

# Configuration Security
SECRET_KEY = "heavy-machinery-secret-key-2026-super-secure"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

router = APIRouter(prefix="/auth", tags=["Authentication"])

# --- Schemas ---

class UserRegisterSchema(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None  # รองรับกรณีไม่ส่งมา
    phone: str | None = None      # รองรับกรณีไม่ส่งมา
    role: Literal['customer', 'provider_admin', 'driver', 'platform_admin']
    company_name: str | None = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class PINSetRequest(BaseModel):
    pin: str = Field(..., min_length=6, max_length=6, description="รหัส PIN 6 หลัก")

class PINLoginRequest(BaseModel):
    email: str
    pin: str = Field(..., min_length=6, max_length=6, description="รหัส PIN 6 หลัก")


# --- Helper Functions ---

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


# --- Endpoints ---

# 1. การลงทะเบียนสมาชิก (Register)
@router.post("/register")
def register(user_data: UserRegisterSchema, db: Session = Depends(get_db)):
    try:
        # 1. เช็คว่ามีอีเมลนี้ในระบบหรือยัง
        existing_user = db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        if User.role == UserRole.PLATFORM_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ไม่อนุญาตให้ลงทะเบียนในสิทธิ์ Platform Admin ผ่านหน้าเว็บ"
            )

        # 2. เข้ารหัสรหัสผ่าน (Password Hashing)
        hashed_password = get_password_hash(user_data.password)
        
        # 3. สร้าง Object User และกำหนดค่าให้ครบถ้วน
        new_user = User(
            full_name=user_data.full_name,
            email=user_data.email,
            hashed_password=hashed_password,
            phone=user_data.phone,
            role=user_data.role
        )
        
        # 4. บันทึกลงฐานข้อมูลจริง
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        print(f"🟢 [SUCCESS] บันทึกผู้ใช้สำเร็จ ID: {new_user.id}, Email: {new_user.email}")
        return {
            "message": "User registered successfully", 
            "user_id": new_user.id,
            "email": new_user.email
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"🔴 [ERROR] เกิดข้อผิดพลาดตอนลงทะเบียน: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal Server Error: {str(e)}"
        )

# 2. การเข้าสู่ระบบด้วย Email & Password (Login)
@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)): # <--- เพิ่ม get_db ตรงนี้
    # 1. ตรวจสอบความถูกต้องของอีเมลและรหัสผ่าน
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="อีเมลหรือรหัสผ่านไม่ถูกต้อง",
        )
    
    # แปลง role ให้เป็น String ชัวร์ๆ เหมือนในฟังก์ชัน login-pin
    user_role_str = user.role.value if hasattr(user.role, 'value') else str(user.role)
    
    # 2. สร้าง Token และแนบ Role ของผู้ใช้คนนั้นกลับไป
    access_token = create_access_token(data={"sub": user.email, "role": user_role_str})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user_role_str,
        "full_name": user.full_name,
        "is_pin_enabled": bool(user.is_pin_enabled and user.pin_code_hash)        
    }

# 3. การตั้งค่าหรือเปลี่ยนรหัส PIN 6 หลัก
@router.post("/set-pin")
def set_pin(
    payload: PINSetRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        # Hash รหัส PIN ก่อนบันทึก
        current_user.pin_code_hash = get_password_hash(payload.pin)
        current_user.is_pin_enabled = True
        
        # 📌 เอา await ออก เพราะเป็น Sync Session
        db.commit()
        db.refresh(current_user)
        
        print(f"🟢 [PIN] ตั้งค่า PIN 6 หลักสำเร็จสำหรับ User ID: {current_user.id}")
        return {
            "success": True, # 📌 เพิ่ม success: True กลับเข้าไปด้วยเพื่อให้ Flutter อ่านค่าผ่าน
            "message": "ตั้งค่ารหัส PIN 6 หลักสำเร็จ"
        }
    
    except Exception as e:
        db.rollback() # 📌 เอา await ออก
        print(f"🔴 [ERROR] ตั้งค่า PIN ไม่สำเร็จ: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to set PIN: {str(e)}"
        )

# 4. การเข้าสู่ระบบด้วย PIN Code 6 หลัก
@router.post("/login-pin")
def login_with_pin(payload: PINLoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    
    if not user or not user.is_pin_enabled or not user.pin_code_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="ยังไม่ได้เปิดใช้งานการเข้าสู่ระบบด้วย PIN หรือไม่พบผู้ใช้งาน"
        )
    
    # ตรวจสอบความถูกต้องของ PIN
    if not verify_password(payload.pin, user.pin_code_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="รหัส PIN ไม่ถูกต้อง"
        )
    
    user_role_str = user.role.value if hasattr(user.role, 'value') else str(user.role)
    
    # สร้าง JWT Token ใหม่ (ใช้ sub เป็น user.email ให้ตรงกับฟังก์ชัน login ปกติ)
    access_token = create_access_token(
        data={"sub": user.email, "role": user_role_str}
    )

    print(f"🟢 [PIN LOGIN] เข้าสู่ระบบด้วย PIN สำเร็จสำหรับ: {user.email}")
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user_role_str,
        "full_name": user.full_name
    }