from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_manager
from app.catalog import service
from app.catalog.schemas import (
    AreaPriceList, AreaPriceResponse, CategoryCreate, CategoryResponse,
    CategoryUpdate, PublicCategory, QuoteResponse,
)
from app.core.database import get_db

router = APIRouter(tags=["Catalog"])
admin_router = APIRouter(tags=["Admin · Catalog"], dependencies=[Depends(require_manager)])


@router.get("/service-categories/", response_model=list[PublicCategory])
def list_categories(db: Session = Depends(get_db)):
    return service.public_categories(db)


@router.get("/quote/", response_model=QuoteResponse)
def get_quote(service_id: int = Query(gt=0), area_id: int = Query(gt=0), db: Session = Depends(get_db)):
    return service.quote(db, service_id, area_id)


@admin_router.get("/categories/", response_model=list[CategoryResponse])
def admin_categories(db: Session = Depends(get_db)):
    return service.categories(db)


@admin_router.post("/categories/", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def admin_create_category(data: CategoryCreate, db: Session = Depends(get_db)):
    return service.create_category(db, data.model_dump())


@admin_router.patch("/categories/{category_id}", response_model=CategoryResponse)
def admin_update_category(category_id: int, data: CategoryUpdate, db: Session = Depends(get_db)):
    return service.update_category(db, category_id, data.model_dump(exclude_unset=True))


@admin_router.get("/services/{service_id}/area-prices", response_model=list[AreaPriceResponse])
def admin_area_prices(service_id: int, db: Session = Depends(get_db)):
    return service.area_prices(db, service_id)


@admin_router.put("/services/{service_id}/area-prices", response_model=list[AreaPriceResponse])
def admin_replace_area_prices(service_id: int, data: AreaPriceList, db: Session = Depends(get_db)):
    return service.replace_area_prices(db, service_id, data.items)
