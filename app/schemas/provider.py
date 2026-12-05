from pydantic import BaseModel
from typing import Optional

class ProviderCreate(BaseModel):
    company_name: str
    tax_id: str
    phone: str
    address: Optional[str] = None

class ProviderResponse(ProviderCreate):
    id: int
    user_id: int

    class Config:
        from_attributes = True
