from pydantic import BaseModel, EmailStr, Field

class PINSetRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=6, description="รหัส PIN 4-6 หลัก")

class PINLoginRequest(BaseModel):
    email: str
    pin: str = Field(..., min_length=4, max_length=6)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    is_pin_enabled: bool  # 📌 ฟิลด์ใหม่สำหรับส่งสถานะ PIN ไปให้ Flutter เช็ก

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str