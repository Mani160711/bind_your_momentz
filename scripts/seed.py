from app import repositories as repo
from app.core.config import settings
from app.database.connection import Factory
from app.models import User
from app.schemas import Staff


def seed():
    owner = Staff(
        full_name=settings.initial_admin_name,
        phone_number=settings.initial_admin_phone,
        role="ADMIN",
    )
    with Factory() as db:
        repo.admins(db)
        existing = repo.staff(db, owner.phone_number)
        if existing and existing.is_primary_admin:
            return
        if existing or db.query(User).filter_by(is_primary_admin=True).first():
            raise RuntimeError("Owner or phone already assigned")
        repo.save(db, User(**owner.model_dump(), is_primary_admin=True))


if __name__ == "__main__":
    seed()
