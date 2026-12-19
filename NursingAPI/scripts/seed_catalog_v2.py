"""Add missing Phase 1 catalog entries without overwriting existing content."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models  # noqa: F401
from app.care_services.models import CareService, ServicePrice
from app.catalog.models import ServiceCategory
from app.catalog.service import invalidate
from app.core.database import SessionLocal

CATEGORIES = [
    ("home-services", "خدمات منزلية"),
    ("doctor-visits", "زيارة طبيب منزلي"),
    ("equipment", "أجهزة طبية"),
    ("home-nursing", "تمريض منزلي"),
]

SERVICES = [
    ("home-services", "lab-sampling", "سحب عينات وتحاليل", 30, "🧪"),
    ("home-services", "xray-home", "أشعة منزلية (X-Ray)", 45, "🩻"),
    ("home-services", "iv-cannula", "تركيب كانيولا", 20, "💉"),
    ("home-services", "iv-infusion", "تعليق محلول", 60, "💧"),
    ("home-services", "injections-iv", "الحقن والمحاليل", 20, "💉"),
    ("home-services", "enema", "حقنة شرجية", 30, "⚕️"),
    ("home-services", "catheter-care", "تركيب ومتابعة القسطرة", 45, "➰"),
    ("home-services", "wound-dressing", "غيار الجروح", 30, "🩹"),
    ("doctor-visits", "doctor-internal", "زيارة طبيب باطنة", 45, "👨‍⚕️"),
    ("doctor-visits", "doctor-neurology", "زيارة طبيب مخ وأعصاب", 45, "🧠"),
    ("doctor-visits", "doctor-urology", "زيارة طبيب مسالك بولية", 45, "🩺"),
    ("doctor-visits", "doctor-surgery", "زيارة طبيب جراحة", 45, "🏥"),
    ("equipment", "vacuum-device", "جهاز فاكيوم", 60, "🧰"),
    ("home-nursing", "home-nursing-24h", "تمريض منزلي 24 ساعة", None, "🕒"),
    ("home-nursing", "home-nursing-visits", "تمريض منزلي — زيارات", 60, "🧑‍⚕️"),
]


def seed_catalog(db: Session):
    categories = {c.slug: c for c in db.scalars(select(ServiceCategory)).all()}
    for order, (slug, title) in enumerate(CATEGORIES, 1):
        if slug not in categories:
            category = ServiceCategory(slug=slug, title_ar=title, sort_order=order)
            db.add(category)
            db.flush()
            categories[slug] = category
    services = {s.slug: s for s in db.scalars(select(CareService)).all()}
    for order, (category, slug, title, duration, icon) in enumerate(SERVICES, 1):
        if slug in services:
            if services[slug].category_id is None:
                services[slug].category_id = categories[category].id
            if not services[slug].icon:
                services[slug].icon = icon
            continue
        item = CareService(
            slug=slug, title_ar=title, icon=icon, category_id=categories[category].id,
            default_duration_minutes=duration, sort_order=order,
            price=ServicePrice(amount=None),
        )
        db.add(item)
        services[slug] = item
    db.flush()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_catalog(session)
        session.commit()
    invalidate()
    print("Catalog additions complete.")
