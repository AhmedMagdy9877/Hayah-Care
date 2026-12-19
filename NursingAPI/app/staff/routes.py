from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_admin, require_manager
from app.core.database import get_db
from app.staff import service
from app.staff.schemas import (
    Credential, Kind, Slot, StaffAdminDetail, StaffAdminListItem, StaffCreate,
    StaffListItem, StaffPublicDetail, StaffUpdate, TimeOffCreate, TimeOffResponse,
)

router = APIRouter(prefix="/staff", tags=["Staff"])
admin_router = APIRouter(prefix="/staff", tags=["Admin · Staff"], dependencies=[Depends(get_current_admin)])
manager_router = APIRouter(prefix="/staff", tags=["Admin · Staff"], dependencies=[Depends(require_manager)])


@router.get("/", response_model=list[StaffListItem])
def list_staff(service_id: int | None = Query(default=None, gt=0),
               area_id: int | None = Query(default=None, gt=0),
               available: Literal["now", "all"] = "all", db: Session = Depends(get_db)):
    return service.public_list(db, service_id, area_id, available)


@router.get("/{staff_id}", response_model=StaffPublicDetail)
def get_staff(staff_id: int, db: Session = Depends(get_db)):
    return service.public_detail(db, staff_id)


@admin_router.get("/", response_model=list[StaffAdminListItem])
def list_admin_staff(kind: Kind | None = None, active: bool | None = None,
                     public: bool | None = None, search: str | None = Query(default=None, max_length=100),
                     db: Session = Depends(get_db)):
    return service.admin_list(db, kind, active, public, search)


@manager_router.post("/", response_model=StaffAdminDetail, status_code=status.HTTP_201_CREATED)
def create_staff(data: StaffCreate, db: Session = Depends(get_db)):
    return service.create(db, data.model_dump())


@manager_router.get("/{staff_id}", response_model=StaffAdminDetail)
def get_admin_staff(staff_id: int, db: Session = Depends(get_db)):
    return service.admin_detail(service.get(db, staff_id))


@manager_router.patch("/{staff_id}", response_model=StaffAdminDetail)
def update_staff(staff_id: int, data: StaffUpdate, db: Session = Depends(get_db)):
    return service.update(db, staff_id, data.model_dump(exclude_unset=True))


@manager_router.put("/{staff_id}/credentials", response_model=list[Credential])
def credentials(staff_id: int, data: list[Credential], db: Session = Depends(get_db)):
    return service.replace_credentials(db, staff_id, data)


@manager_router.put("/{staff_id}/services", response_model=list[int])
def services(staff_id: int, data: list[int], db: Session = Depends(get_db)):
    return service.replace_links(db, staff_id, data, "services")


@manager_router.put("/{staff_id}/areas", response_model=list[int])
def areas(staff_id: int, data: list[int], db: Session = Depends(get_db)):
    return service.replace_links(db, staff_id, data, "areas")


@manager_router.put("/{staff_id}/availability", response_model=list[Slot])
def availability(staff_id: int, data: list[Slot], db: Session = Depends(get_db)):
    return service.replace_availability(db, staff_id, data)


@manager_router.get("/{staff_id}/time-off", response_model=list[TimeOffResponse])
def time_off(staff_id: int, db: Session = Depends(get_db)):
    return service.admin_detail(service.get(db, staff_id))["time_off"]


@manager_router.post("/{staff_id}/time-off", response_model=TimeOffResponse, status_code=status.HTTP_201_CREATED)
def add_time_off(staff_id: int, data: TimeOffCreate, db: Session = Depends(get_db)):
    return service.add_time_off(db, staff_id, data.model_dump())


@manager_router.delete("/{staff_id}/time-off/{time_off_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_time_off(staff_id: int, time_off_id: int, db: Session = Depends(get_db)):
    service.delete_time_off(db, staff_id, time_off_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
