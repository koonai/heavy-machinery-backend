from pydantic import BaseModel, EmailStr
from typing import Optional

class DriverCreate(BaseModel):
    full_name: str
    email: EmailStr
    phone: str
    password: str
    line_user_id: Optional[str] = None

class DriverUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    password: Optional[str] = None
    is_active: Optional[bool] = None
    line_user_id: Optional[str] = None

class DriverResponse(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str
    is_active: bool
    provider_id: Optional[int] = None
    line_user_id: Optional[str] = None
    
    class Config:
        from_attributes = True
