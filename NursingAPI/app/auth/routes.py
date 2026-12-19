from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.auth import repository, service
from app.auth.dependencies import CurrentAdmin, get_current_admin
from app.auth.schemas import (
    AdminResponse,
    AdminUserListItem,
    ChangePasswordRequest,
    TokenResponse,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import client_ip, enforce

router = APIRouter(
    prefix="/auth",
    tags=["Auth"]
)


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    # brute-force protection: per IP and per target email
    enforce(
        f"rl:login:ip:{client_ip(request)}",
        settings.LOGIN_RATE_LIMIT,
        settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
    )
    enforce(
        f"rl:login:email:{form.username.lower()}",
        settings.LOGIN_RATE_LIMIT,
        settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
    )

    # OAuth2 form field is called "username"; we put the email in it
    token = service.login(db, form.username, form.password)

    return TokenResponse(access_token=token)


@router.get("/me", response_model=AdminResponse)
def me(admin: CurrentAdmin):
    return admin


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: ChangePasswordRequest,
    admin: CurrentAdmin,
    db: Session = Depends(get_db)
):
    enforce(f"rl:auth:change-password:admin:{admin.id}", 5, 900)
    service.change_password(db, admin, data.current_password, data.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


admin_router = APIRouter(
    prefix="/users",
    tags=["Admin · Users"],
    dependencies=[Depends(get_current_admin)]
)


@admin_router.get("/", response_model=list[AdminUserListItem])
def admin_list_users(db: Session = Depends(get_db)):
    return repository.list_users(db)
