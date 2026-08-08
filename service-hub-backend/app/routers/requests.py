from typing import Optional, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RequestStatus, Role, User
from app.schemas import (
    ServiceRequestCreate,
    ServiceRequestOut,
    ServiceRequestDetail,
    StatusUpdate,
)
from app.security import require_role, get_current_user
from app.services import request_service

router = APIRouter(prefix="/requests", tags=["service-requests"])


@router.post("", response_model=ServiceRequestOut, status_code=201)
async def create_service_request(
    payload: ServiceRequestCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(Role.CUSTOMER)),
):
    """Step 1-7 of the customer flow: submit a new service request."""
    return request_service.create_request(db, user.id, payload)


@router.get("", response_model=List[ServiceRequestOut])
async def list_service_requests(
    customer_id: Optional[str] = Query(None),
    provider_id: Optional[str] = Query(None),
    status_filter: Optional[RequestStatus] = Query(None, alias="status"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    List requests — scoped to what the caller is allowed to see (their own
    requests as a customer, their assigned jobs or the open pool as a
    provider). See request_service.list_requests for the exact rules.
    """
    return request_service.list_requests(
        db, user.id, user.role.value, customer_id, provider_id, status_filter, limit, offset
    )


@router.get("/{request_id}", response_model=ServiceRequestDetail)
async def get_service_request(
    request_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Step 8: full request detail, including the status timeline for tracking."""
    return request_service.get_request(db, request_id, user.id, user.role.value)


@router.post("/{request_id}/accept", response_model=ServiceRequestOut)
async def accept_service_request(
    request_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(Role.PROVIDER)),
):
    """Provider accepts a new request — assigns them and moves status to ACCEPTED."""
    return request_service.accept_request(db, request_id, user.id)


@router.post("/{request_id}/reject", response_model=ServiceRequestOut)
async def reject_service_request(
    request_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(Role.PROVIDER)),
):
    """Provider declines — request reopens (REQUEST_SENT) for other providers."""
    return request_service.reject_request(db, request_id, user.id)


@router.patch("/{request_id}/status", response_model=ServiceRequestOut)
async def update_service_request_status(
    request_id: str,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Move the request forward: ACCEPTED -> ON_THE_WAY -> SERVICE_STARTED -> COMPLETED,
    or CANCELLED from any non-terminal state. Invalid jumps are rejected (409);
    acting as the wrong role/party for a given transition is rejected (403).
    """
    return request_service.update_status(
        db, request_id, payload.status, user.id, user.role.value, payload.note
    )
