"""
Fill the DB with the website's initial content (taken from the HTML).
Idempotent: safe to run more than once.

    python -m scripts.seed
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

# load ALL models first so relationship("...") names resolve
from app import models

_ = models.__all__
from app.areas.models import Area
from app.care_services.models import CareService, PriceUnit, ServicePrice
from app.core.database import SessionLocal
from app.site_settings.models import ProcessStep, SiteSettings, TrustItem

# (slug, title, description, icon, price unit)  -- order = display order
SERVICES = [
    ("injections-iv", "الحقن والمحاليل",
     "تنفيذ الإجراءات الموصوفة طبيًا بواسطة شخص مؤهل، بعد مراجعة التعليمات والحالة.",
     "💉", PriceUnit.visit),
    ("wound-dressing", "غيار الجروح",
     "العناية بالجروح وتغيير الضمادات وفق خطة العلاج وإرشادات الفريق المعالج.",
     "🩹", PriceUnit.visit),
    ("vital-signs", "قياس العلامات الحيوية",
     "قياس الضغط والنبض والحرارة ومعدل التنفس وتشبع الأكسجين حسب الحاجة.",
     "🩺", PriceUnit.visit),
    ("elderly-care", "رعاية كبار السن",
     "مساعدة ورعاية يومية وفق احتياجات الشخص ونطاق الخدمة المتاح.",
     "🧓", PriceUnit.shift),
    ("post-op-care", "رعاية ما بعد العمليات",
     "متابعة تمريضية منزلية وفق تعليمات الخروج وخطة الفريق الطبي المعالج.",
     "🏡", PriceUnit.visit),
    ("lab-sampling", "سحب عينات وتحاليل",
     "طلب خدمة سحب العينة بالتنسيق مع جهة معملية مناسبة وحسب التوفر.",
     "🧪", PriceUnit.visit),
    ("catheter-care", "تركيب ومتابعة القسطرة",
     "إجراءات القسطرة والعناية بها بواسطة ممارس مؤهل ووفق الإرشادات الطبية.",
     "➰", PriceUnit.visit),
    ("home-nursing-24h", "تمريض منزلي 24 ساعة",
     "إمكانية تنسيق رعاية ممتدة حسب التقييم، وتوفر الطاقم، والاتفاق المسبق.",
     "🕒", PriceUnit.day),
]

AREAS = ["بندر الفيوم", "إطسا", "سنورس", "طامية", "يوسف الصديق", "إبشواي"]

TRUST_ITEMS = [
    ("📍", "داخل الفيوم", "نطاق الخدمة الأساسي"),
    ("🏠", "رعاية منزلية", "راحة للمريض والأسرة"),
    ("🤝", "تنسيق مسبق", "تحديد الخدمة والموعد"),
]

STEPS = [
    ("ابعت طلبك", "اكتب اسمك ووسيلة التواصل والخدمة المطلوبة والمنطقة."),
    ("نراجع التفاصيل", "يتم التواصل لتوضيح الاحتياج والتأكد من نطاق الخدمة والتوفر."),
    ("تأكيد الموعد", "يتم الاتفاق على الموعد والتكلفة وأي تعليمات ضرورية قبل الزيارة."),
]


def seed(db: Session) -> None:
    if db.get(SiteSettings, 1) is None:
        db.add(SiteSettings(
            id=1,
            brand_name_ar="حياة كير",
            brand_name_en="Hayah Care",
            tagline_ar="الرعاية لحد باب بيتك",
            logo_url="logo.webp",   # file next to the frontend's index.html
            hero_eyebrow="خدمات تمريض منزلي • الفيوم",
            hero_title="رعاية صحية أقرب ليك، في راحة بيتك.",
            hero_subtitle="بنساعدك توصل لخدمات التمريض المنزلي والمتابعة الأساسية، "
                          "مع احترام خصوصية المريض والتنسيق المسبق لاحتياجاته.",
            emergency_notice="هذا الموقع ليس خدمة إسعاف أو طوارئ. عند وجود صعوبة شديدة في "
                             "التنفس أو ألم صدر شديد أو فقدان وعي أو نزيف خطير، اطلب الإسعاف فورًا.",
            footer_text="رعاية تمريضية منزلية — الفيوم",
            trust_items=[
                TrustItem(icon=i, title=t, subtitle=s, sort_order=n)
                for n, (i, t, s) in enumerate(TRUST_ITEMS, start=1)
            ],
            steps=[
                ProcessStep(step_number=n, title=t, description=d)
                for n, (t, d) in enumerate(STEPS, start=1)
            ],
        ))

    existing_slugs = set(db.scalars(select(CareService.slug)).all())

    for order, (slug, title, description, icon, unit) in enumerate(SERVICES, start=1):
        if slug in existing_slugs:
            continue

        db.add(CareService(
            slug=slug,
            title_ar=title,
            description_ar=description,
            icon=icon,
            sort_order=order,
            # amount stays NULL until the owner sets the real price
            price=ServicePrice(unit=unit),
        ))

    existing_areas = set(db.scalars(select(Area.name_ar)).all())

    for name in AREAS:
        if name not in existing_areas:
            db.add(Area(name_ar=name))

    db.flush()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
        session.commit()

    print("Seed done.")