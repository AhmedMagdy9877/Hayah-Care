# Import every model so SQLAlchemy can resolve relationship("...") names
# and Alembic can see all tables in Base.metadata.
from app.auth.models import AdminUser
from app.care_services.models import CareService, ServicePrice
from app.areas.models import Area
from app.catalog.models import ServiceCategory, ServiceAreaPrice
from app.staff.models import StaffMember, StaffCredential, StaffService, StaffArea, StaffAvailability, StaffTimeOff
from app.customers.models import Customer
from app.service_requests.models import ServiceRequest, RequestStatusHistory
from app.site_settings.models import SiteSettings, TrustItem, ProcessStep

__all__ = [
    "AdminUser",
    "CareService",
    "ServicePrice",
    "Area",
    "ServiceCategory",
    "ServiceAreaPrice",
    "StaffMember", "StaffCredential", "StaffService", "StaffArea", "StaffAvailability", "StaffTimeOff",
    "Customer",
    "ServiceRequest",
    "RequestStatusHistory",
    "SiteSettings",
    "TrustItem",
    "ProcessStep",
]
