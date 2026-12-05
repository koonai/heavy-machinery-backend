from pydantic import BaseModel
from typing import Optional
from app.models.machinery import MachineryStatus

class MachineryCreate(BaseModel):
    name: str
    category: str
    license_plate: Optional[str] = None
    hourly_rate: float = 0.0
    daily_rate: float = 0.0
    status: MachineryStatus = MachineryStatus.AVAILABLE
    description: Optional[str] = None

class MachineryUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    license_plate: Optional[str] = None
    hourly_rate: Optional[float] = None
    daily_rate: Optional[float] = None
    status: Optional[MachineryStatus] = None
    description: Optional[str] = None

class MachineryResponse(MachineryCreate):
    id: int
    provider_id: int

    class Config:
        from_attributes = True
