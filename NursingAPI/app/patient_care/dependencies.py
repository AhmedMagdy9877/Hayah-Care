from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import oauth2_scheme
from app.auth.models import AdminRole, AdminUser
from app.core.config import settings
from app.core.database import get_db
from app.core.domain_errors import DomainError
from app.patient_care.models import CareAccount


def create_token(account):
    now = datetime.now(timezone.utc)
    return jwt.encode({'sub': f'care:{account.id}', 'aud': 'hayah-care', 'ver': account.token_version,
                       'iat': now, 'exp': now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)},
                      settings.SECRET_KEY, algorithm='HS256')


def current_actor(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        if not token:
            raise ValueError('Missing token')
        claims = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'], options={'require': ['exp', 'sub'], 'verify_aud': False})
        subject = claims['sub']
        if subject.startswith('care:') and claims.get('aud') == 'hayah-care':
            account = db.get(CareAccount, int(subject.split(':')[1]))
            if not account or not account.is_active or account.token_version != claims.get('ver'):
                raise ValueError('Disabled or expired')
            return {'id': account.id, 'key': subject, 'role': account.role, 'name': account.full_name}
        if 'aud' in claims:
            raise ValueError('Invalid audience')
        admin = db.get(AdminUser, int(subject))
        if not admin or not admin.is_active or admin.role not in (AdminRole.owner, AdminRole.admin):
            raise ValueError('Manager required')
        return {'id': admin.id, 'key': f'admin:{admin.id}', 'role': 'admin', 'name': admin.full_name}
    except (jwt.PyJWTError, ValueError, KeyError, AttributeError) as exc:
        raise DomainError(401, 'NOT_AUTHENTICATED', 'Sign in with an active authorized account.') from exc
