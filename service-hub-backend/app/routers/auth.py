from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import OtpRequestIn, OtpVerifyIn, RefreshIn, TokenOut, UserOut
from app.services import auth_service
from app.security import create_access_token, create_refresh_token, decode_token, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/otp/request")
async def request_otp(payload: OtpRequestIn, db: Session = Depends(get_db)):
    """Send (or in dev, return) a one-time code for this phone number."""
    return auth_service.request_otp(db, payload.phone)


@router.post("/otp/verify", response_model=TokenOut)
async def verify_otp(payload: OtpVerifyIn, db: Session = Depends(get_db)):
    """
    Verify the code. Creates the user on first login (role fixed at
    that point), then returns an access + refresh token pair.
    """
    user = auth_service.verify_otp(db, payload.phone, payload.code, payload.role, payload.name)
    return TokenOut(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
        user=UserOut.model_validate(user),
    )


@router.post("/refresh", response_model=TokenOut)
async def refresh_token(payload: RefreshIn, db: Session = Depends(get_db)):
    """Exchange a valid refresh token for a new access + refresh pair."""
    claims = decode_token(payload.refresh_token)
    if claims.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Expected a refresh token")

    user = db.get(User, claims.get("sub"))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists")

    return TokenOut(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
async def read_current_user(user: User = Depends(get_current_user)):
    return user
