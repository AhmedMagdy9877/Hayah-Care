from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.areas import repository
from app.areas.schemas import AreaResponse
from app.core import cache
from app.catalog import service as catalog
from app.core.exceptions import AreaAlreadyExistsError, AreaNotFoundError

PUBLIC_CACHE_KEY = "cache:areas:public"


def get_public_areas(db: Session) -> list[dict]:
    cached = cache.get_json(PUBLIC_CACHE_KEY)

    if cached is not None:
        return cached

    data = [
        AreaResponse.model_validate(a).model_dump(mode="json")
        for a in repository.get_all(db, only_active=True)
    ]

    cache.set_json(PUBLIC_CACHE_KEY, data)

    return data


def get_all_areas(db: Session):
    return repository.get_all(db, only_active=False)


def get_area(db: Session, area_id: int):
    area = repository.get_by_id(db, area_id)

    if area is None:
        raise AreaNotFoundError(f"Area {area_id} does not exist")

    return area


def create_area(db: Session, data: dict):
    try:
        if repository.get_by_name(db, data["name_ar"]):
            raise AreaAlreadyExistsError("Area already exists")

        area = repository.create(db, data)

        db.commit()
        db.refresh(area)

    except IntegrityError as exc:
        db.rollback()

        raise AreaAlreadyExistsError("Area already exists") from exc

    except Exception:
        db.rollback()
        raise

    cache.delete(PUBLIC_CACHE_KEY)
    catalog.invalidate()

    return area


def update_area(db: Session, area_id: int, data: dict):
    area = get_area(db, area_id)

    # name_ar / governorate / is_active are NOT NULL; transport_fee may be cleared
    data = {
        k: v for k, v in data.items()
        if v is not None or k == "transport_fee"
    }

    if not data:
        return area

    try:
        if "name_ar" in data:
            existing = repository.get_by_name(db, data["name_ar"])

            if existing and existing.id != area_id:
                raise AreaAlreadyExistsError("Area name already used")

        repository.update(db, area, data)

        db.commit()
        db.refresh(area)

    except IntegrityError as exc:
        db.rollback()

        raise AreaAlreadyExistsError("Area already exists") from exc

    except Exception:
        db.rollback()
        raise

    cache.delete(PUBLIC_CACHE_KEY)
    catalog.invalidate()

    return area
