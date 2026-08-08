import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, Float, DateTime, ForeignKey, Integer, Boolean, Enum as SAEnum
from sqlalchemy.orm import relationship

from app.database import Base


def new_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    CUSTOMER = "customer"
    PROVIDER = "provider"


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=new_id)
    phone = Column(String, nullable=False, unique=True, index=True)
    name = Column(String, nullable=True)
    role = Column(SAEnum(Role), nullable=False, default=Role.CUSTOMER)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class OtpCode(Base):
    __tablename__ = "otp_codes"

    id = Column(String, primary_key=True, default=new_id)
    phone = Column(String, nullable=False, index=True)
    code_hash = Column(String, nullable=False)
    attempts = Column(Integer, nullable=False, default=0)
    consumed = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class RequestStatus(str, enum.Enum):
    REQUEST_SENT = "request_sent"
    PROVIDER_REVIEWING = "provider_reviewing"
    ACCEPTED = "accepted"
    ON_THE_WAY = "on_the_way"
    SERVICE_STARTED = "service_started"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Priority(str, enum.Enum):
    NORMAL = "normal"
    URGENT = "urgent"
    EMERGENCY = "emergency"


# Allowed forward transitions. Cancellation is allowed from any non-terminal state.
ALLOWED_TRANSITIONS = {
    RequestStatus.REQUEST_SENT: {RequestStatus.PROVIDER_REVIEWING, RequestStatus.CANCELLED},
    RequestStatus.PROVIDER_REVIEWING: {RequestStatus.ACCEPTED, RequestStatus.CANCELLED},
    RequestStatus.ACCEPTED: {RequestStatus.ON_THE_WAY, RequestStatus.CANCELLED},
    RequestStatus.ON_THE_WAY: {RequestStatus.SERVICE_STARTED, RequestStatus.CANCELLED},
    RequestStatus.SERVICE_STARTED: {RequestStatus.COMPLETED, RequestStatus.CANCELLED},
    RequestStatus.COMPLETED: set(),
    RequestStatus.CANCELLED: set(),
}


class ServiceRequest(Base):
    __tablename__ = "service_requests"

    id = Column(String, primary_key=True, default=new_id)

    customer_id = Column(String, nullable=False, index=True)
    provider_id = Column(String, nullable=True, index=True)

    service_type = Column(String, nullable=False)          # e.g. "electrician"
    description = Column(Text, nullable=False)
    image_url = Column(String, nullable=True)

    location_text = Column(String, nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)

    priority = Column(SAEnum(Priority), nullable=False, default=Priority.NORMAL)
    status = Column(SAEnum(RequestStatus), nullable=False, default=RequestStatus.REQUEST_SENT, index=True)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    status_events = relationship(
        "StatusEvent", back_populates="request",
        cascade="all, delete-orphan", order_by="StatusEvent.created_at",
    )


class StatusEvent(Base):
    __tablename__ = "status_events"

    id = Column(String, primary_key=True, default=new_id)
    request_id = Column(String, ForeignKey("service_requests.id"), nullable=False, index=True)

    status = Column(SAEnum(RequestStatus), nullable=False)
    note = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    request = relationship("ServiceRequest", back_populates="status_events")
