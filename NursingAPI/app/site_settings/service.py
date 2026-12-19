from sqlalchemy.orm import Session

from app.core import cache
from app.core.exceptions import SiteSettingsNotFoundError
from app.site_settings import repository
from app.site_settings.schemas import SiteSettingsResponse

PUBLIC_CACHE_KEY = "cache:site:public"

NOT_NULLABLE = {
    "brand_name_ar", "brand_name_en", "service_city",
    "primary_color", "secondary_color", "background_color",
}


def _get_or_404(db: Session):
    site = repository.get(db)

    if site is None:
        raise SiteSettingsNotFoundError(
            "Site settings are not initialised. Run: python -m scripts.seed"
        )

    return site


def get_public_site(db: Session) -> dict:
    cached = cache.get_json(PUBLIC_CACHE_KEY)

    if cached is not None:
        return cached

    site = _get_or_404(db)

    data = SiteSettingsResponse.model_validate(site).model_dump(mode="json")

    cache.set_json(PUBLIC_CACHE_KEY, data)

    return data


def get_admin_site(db: Session):
    return _get_or_404(db)


def update_site(db: Session, data: dict):
    site = _get_or_404(db)

    # nullable columns can be cleared with null; NOT NULL ones cannot
    data = {
        k: v for k, v in data.items()
        if v is not None or k not in NOT_NULLABLE
    }

    try:
        repository.update(db, site, data)
        db.commit()

    except Exception:
        db.rollback()
        raise

    cache.delete(PUBLIC_CACHE_KEY)

    return repository.get(db)


def replace_trust_items(db: Session, items: list[dict]):
    site = _get_or_404(db)

    try:
        repository.replace_trust_items(db, site, items)
        db.commit()

    except Exception:
        db.rollback()
        raise

    cache.delete(PUBLIC_CACHE_KEY)

    return repository.get(db)


def replace_steps(db: Session, steps: list[dict]):
    site = _get_or_404(db)

    try:
        repository.replace_steps(db, site, steps)
        db.commit()

    except Exception:
        db.rollback()
        raise

    cache.delete(PUBLIC_CACHE_KEY)

    return repository.get(db)
