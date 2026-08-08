from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, Field, ConfigDict, field_validator

from app.models import RequestStatus, Priority, Role


# ---------- Auth ----------

class OtpRequestIn(BaseModel):
    phone: str = Field(..., min_length=8, max_length=15, examples=["+919876543210"])

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, v: str) -> str:
        v = v.strip().replace(" ", "")
        if not v.replace("+", "").isdigit():
            raise ValueError("Phone number must contain only digits (and an optional leading +)")
        return v


class OtpVerifyIn(OtpRequestIn):
    code: str = Field(..., min_length=4, max_length=6)
    role: Role = Role.CUSTOMER  # only used the first time this phone registers
    name: Optional[str] = Field(None, max_length=120)


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    phone: str
    name: Optional[str] = None
    role: Role


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Service requests ----------

class ServiceRequestCreate(BaseModel):
    service_type: str = Field(..., min_length=1, max_length=100, examples=["electrician"])
    description: str = Field(..., min_length=1, max_length=2000)
    image_url: Optional[str] = Field(None, max_length=1000)
    location_text: str = Field(..., min_length=1, max_length=300, description="Human-readable location, e.g. village/block")
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lng: Optional[float] = Field(None, ge=-180, le=180)
    priority: Priority = Priority.NORMAL


class StatusUpdate(BaseModel):
    status: RequestStatus
    note: Optional[str] = Field(None, max_length=500)


class StatusEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    status: RequestStatus
    note: Optional[str] = None
    created_at: datetime


class ServiceRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    customer_id: str
    provider_id: Optional[str] = None
    service_type: str
    description: str
    image_url: Optional[str] = None
    location_text: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    priority: Priority
    status: RequestStatus
    created_at: datetime
    updated_at: datetime


class ServiceRequestDetail(ServiceRequestOut):
    status_events: List[StatusEventOut] = []
