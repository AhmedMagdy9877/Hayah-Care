from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_manager
from app.core.database import get_db
from app.site_settings import service
from app.site_settings.schemas import (
    AdminSiteSettingsResponse,
    SiteSettingsResponse,
    SiteSettingsUpdate,
    StepsReplace,
    TrustItemsReplace,
)

# ---------------- public ----------------
router = APIRouter(
    prefix="/site",
    tags=["Site"]
)


@router.get("/", response_model=SiteSettingsResponse)
def get_site(db: Session = Depends(get_db)):
    """Everything the landing page needs: brand, theme, contact, hero, trust items, steps."""
    return service.get_public_site(db)


# ---------------- admin (owner / admin) ----------------
admin_router = APIRouter(
    prefix="/site",
    tags=["Admin · Site"],
    dependencies=[Depends(require_manager)]
)


@admin_router.get("/", response_model=AdminSiteSettingsResponse)
def admin_get_site(db: Session = Depends(get_db)):
    return service.get_admin_site(db)


@admin_router.patch("/", response_model=AdminSiteSettingsResponse)
def admin_update_site(
    data: SiteSettingsUpdate,
    db: Session = Depends(get_db)
):
    return service.update_site(db, data.model_dump(exclude_unset=True))


@admin_router.put("/trust-items", response_model=AdminSiteSettingsResponse)
def admin_replace_trust_items(
    data: TrustItemsReplace,
    db: Session = Depends(get_db)
):
    return service.replace_trust_items(
        db,
        [item.model_dump() for item in data.items]
    )


@admin_router.put("/steps", response_model=AdminSiteSettingsResponse)
def admin_replace_steps(
    data: StepsReplace,
    db: Session = Depends(get_db)
):
    return service.replace_steps(
        db,
        [step.model_dump() for step in data.steps]
    )
