from sqlalchemy.orm import Session

from app.auth import repository
from app.core.exceptions import InvalidCredentialsError, WrongCurrentPasswordError
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    verify_password,
)


def login(db: Session, email: str, password: str) -> str:
    admin = repository.get_by_email(db, email)

    if admin is None:
        # same CPU cost as a real check => no user enumeration by timing
        verify_password(password, DUMMY_HASH)

        raise InvalidCredentialsError("Incorrect email or password")

    password_ok = verify_password(password, admin.password_hash)

    # same message for wrong password / disabled account
    if not password_ok or not admin.is_active:
        raise InvalidCredentialsError("Incorrect email or password")

    try:
        repository.touch_last_login(db, admin)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return create_access_token(admin.id, admin.role.value)


def change_password(db: Session, admin, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, admin.password_hash):
        raise WrongCurrentPasswordError("كلمة المرور الحالية غير صحيحة")

    try:
        admin.password_hash = hash_password(new_password)
        db.commit()
    except Exception:
        db.rollback()
        raise
