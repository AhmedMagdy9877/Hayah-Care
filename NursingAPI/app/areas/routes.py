from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.areas import service
from app.areas.schemas import (
    AdminAreaResponse,
    AreaCreate,
    AreaResponse,
    AreaUpdate,
)
from app.auth.dependencies import require_manager
from app.core.database import get_db

router = APIRouter(
    prefix="/areas",
    tags=["Areas"]
)


@router.get("/", response_model=list[AreaResponse])
def list_areas(db: Session = Depends(get_db)):
    return service.get_public_areas(db)


admin_router = APIRouter(
    prefix="/areas",
    tags=["Admin · Areas"],
    dependencies=[Depends(require_manager)]
)


@admin_router.get("/", response_model=list[AdminAreaResponse])
def admin_list_areas(db: Session = Depends(get_db)):
    return service.get_all_areas(db)


@admin_router.post(
    "/",
    response_model=AdminAreaResponse,
    status_code=status.HTTP_201_CREATED
)
def admin_create_area(data: AreaCreate, db: Session = Depends(get_db)):
    return service.create_area(db, data.model_dump())


@admin_router.patch("/{area_id}", response_model=AdminAreaResponse)
def admin_update_area(
    area_id: int,
    data: AreaUpdate,
    db: Session = Depends(get_db)
):
    return service.update_area(
        db,
        area_id,
        data.model_dump(exclude_unset=True)
    )
