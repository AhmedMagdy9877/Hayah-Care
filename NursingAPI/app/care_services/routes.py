from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_manager
from app.care_services import service
from app.care_services.schemas import (
    AdminServiceResponse,
    PriceUpdate,
    ServiceCreate,
    ServiceResponse,
    ServiceUpdate,
)
from app.core.database import get_db

# ---------------- public ----------------
router = APIRouter(
    prefix="/services",
    tags=["Services"]
)


@router.get("/", response_model=list[ServiceResponse])
def list_services(db: Session = Depends(get_db)):
    return service.get_public_services(db)


@router.get("/{slug}", response_model=ServiceResponse)
def get_service(slug: str, db: Session = Depends(get_db)):
    return service.get_public_service_by_slug(db, slug)


# ---------------- admin (owner / admin) ----------------
admin_router = APIRouter(
    prefix="/services",
    tags=["Admin · Services"],
    dependencies=[Depends(require_manager)]
)


@admin_router.get("/", response_model=list[AdminServiceResponse])
def admin_list_services(db: Session = Depends(get_db)):
    return service.get_all_services(db)


@admin_router.post(
    "/",
    response_model=AdminServiceResponse,
    status_code=status.HTTP_201_CREATED
)
def admin_create_service(
    data: ServiceCreate,
    db: Session = Depends(get_db)
):
    return service.create_service(db, data.model_dump())


@admin_router.patch("/{service_id}", response_model=AdminServiceResponse)
def admin_update_service(
    service_id: int,
    data: ServiceUpdate,
    db: Session = Depends(get_db)
):
    return service.update_service(
        db,
        service_id,
        data.model_dump(exclude_unset=True)
    )


@admin_router.patch("/{service_id}/price", response_model=AdminServiceResponse)
def admin_update_price(
    service_id: int,
    data: PriceUpdate,
    db: Session = Depends(get_db)
):
    # exclude_unset (NOT exclude_none): sending {"amount": null} clears the price
    return service.update_service_price(
        db,
        service_id,
        data.model_dump(exclude_unset=True)
    )
