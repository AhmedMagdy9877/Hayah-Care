from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.site_settings.models import ProcessStep, SiteSettings, TrustItem


def get(db: Session):
    statement = (
        select(SiteSettings)
        .options(
            selectinload(SiteSettings.trust_items),
            selectinload(SiteSettings.steps)
        )
        .where(SiteSettings.id == 1)
        .execution_options(populate_existing=True)
    )

    return db.scalars(statement).first()


def update(db: Session, site: SiteSettings, data: dict):
    for key, value in data.items():
        setattr(site, key, value)

    db.flush()
    return site


def replace_trust_items(db: Session, site: SiteSettings, items: list[dict]):
    site.trust_items.clear()
    db.flush()

    for index, item in enumerate(items, start=1):
        site.trust_items.append(TrustItem(sort_order=index, **item))

    db.flush()


def replace_steps(db: Session, site: SiteSettings, steps: list[dict]):
    # delete FIRST and flush: otherwise SQLAlchemy runs INSERTs before DELETEs
    # and (site_id, step_number) UNIQUE would be violated.
    site.steps.clear()
    db.flush()

    for number, step in enumerate(steps, start=1):
        site.steps.append(ProcessStep(step_number=number, **step))

    db.flush()
