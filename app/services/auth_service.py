"""
Auth business logic.

Rate limiting here is a simple in-memory counter — fine for a single
process during dev/early production. Once you run multiple workers or
instances, move this to Redis (INCR + EXPIRE) so all workers share the
same counters.
"""
import logging
import os
from datetime import datetime, timedelta, timezone
from collections import defaultdict, deque

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import User, OtpCode, Role
from app.security import generate_otp, hash_otp, verify_otp_hash

logger = logging.getLogger("service_hub.auth")

OTP_TTL_MINUTES = 5
MAX_OTP_ATTEMPTS = 5
MAX_REQUESTS_PER_WINDOW = 3
WINDOW_MINUTES = 10

# phone -> deque of request timestamps, for the rate limiter
_request_log: dict[str, deque] = defaultdict(deque)


def _rate_limit(phone: str) -> None:
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(minutes=WINDOW_MINUTES)
    log = _request_log[phone]
    while log and log[0] < window_start:
        log.popleft()
    if len(log) >= MAX_REQUESTS_PER_WINDOW:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many OTP requests. Try again in a few minutes.",
        )
    log.append(now)


def request_otp(db: Session, phone: str) -> dict:
    _rate_limit(phone)

    code = generate_otp()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_TTL_MINUTES)

    otp = OtpCode(phone=phone, code_hash=hash_otp(phone, code), expires_at=expires_at)
    db.add(otp)
    db.commit()

    # TODO: wire up a real SMS provider (e.g. MSG91, Twilio) here in production.
    # For now we log it server-side so local/dev testing doesn't need SMS.
    logger.info(f"OTP for {phone}: {code} (expires in {OTP_TTL_MINUTES} min)")

    result = {"message": "OTP sent", "expires_in_seconds": OTP_TTL_MINUTES * 60}
    if os.getenv("ENV", "development") != "production":
        result["dev_otp"] = code  # never included outside dev/local
    return result


def verify_otp(db: Session, phone: str, code: str, role: Role, name: str | None) -> User:
    otp = (
        db.query(OtpCode)
        .filter(OtpCode.phone == phone, OtpCode.consumed.is_(False))
        .order_by(OtpCode.created_at.desc())
        .first()
    )
    if not otp:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No pending OTP for this number")

    now = datetime.now(timezone.utc)
    expires_at = otp.expires_at if otp.expires_at.tzinfo else otp.expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP has expired, request a new one")

    if otp.attempts >= MAX_OTP_ATTEMPTS:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many incorrect attempts")

    if not verify_otp_hash(phone, code, otp.code_hash):
        otp.attempts += 1
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect OTP")

    otp.consumed = True
    db.commit()

    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        user = User(phone=phone, name=name, role=role)
        db.add(user)
        db.commit()
        db.refresh(user)

    return user
