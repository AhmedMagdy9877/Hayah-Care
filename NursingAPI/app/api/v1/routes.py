from fastapi import APIRouter

from app.areas import routes as areas
from app.catalog import routes as catalog
from app.staff import routes as staff
from app.scheduling import routes as scheduling
from app.auth import routes as auth
from app.care_services import routes as care_services
from app.service_requests import routes as service_requests
from app.site_settings import routes as site_settings
from app.patient_care import routes as patient_care

router = APIRouter()

# ---- public ----
router.include_router(site_settings.router)
router.include_router(care_services.router)
router.include_router(areas.router)
router.include_router(catalog.router)
router.include_router(staff.router)
router.include_router(service_requests.router)
router.include_router(auth.router)
router.include_router(patient_care.router)

# ---- admin (JWT) : everything under /admin ----
admin = APIRouter(prefix="/admin")

admin.include_router(auth.admin_router)
admin.include_router(service_requests.admin_router)
admin.include_router(care_services.admin_router)
admin.include_router(areas.admin_router)
admin.include_router(catalog.admin_router)
admin.include_router(staff.admin_router)
admin.include_router(staff.manager_router)
admin.include_router(scheduling.router)
admin.include_router(scheduling.manager_router)
admin.include_router(site_settings.admin_router)

router.include_router(admin)
