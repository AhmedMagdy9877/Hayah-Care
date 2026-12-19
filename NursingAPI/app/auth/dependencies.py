from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.auth import repository
from app.auth.models import AdminRole, AdminUser
from app.core.database import get_db
from app.core.exceptions import NotAuthenticatedError, PermissionDeniedError
from app.core.security import decode_access_token

# auto_error=False => WE raise the error, so it uses our JSON error format
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False
)


def get_current_admin(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> AdminUser:
    if not token:
        raise NotAuthenticatedError("Not authenticated")

    admin_id = decode_access_token(token)

    admin = repository.get_by_id(db, admin_id)

    # re-check the DB on every request: a disabled admin loses access
    # immediately instead of when the token expires
    if admin is None or not admin.is_active:
        raise NotAuthenticatedError("Account not found or disabled")

    return admin


def require_roles(*roles: AdminRole):
    def checker(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
        if admin.role not in roles:
            raise PermissionDeniedError(
                "You do not have permission to perform this action"
            )

        return admin

    return checker


CurrentAdmin = Annotated[AdminUser, Depends(get_current_admin)]

# owner / admin only (catalog, prices, areas, site content)
require_manager = require_roles(AdminRole.owner, AdminRole.admin)
