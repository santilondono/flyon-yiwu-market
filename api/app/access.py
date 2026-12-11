"""Control de acceso a listas: admin ve cualquiera; no-admin solo las suyas o las de dueños no-admin."""
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ProductList, User


def get_visible_list(db: Session, list_id: int, user: User) -> tuple[ProductList, User]:
    row = db.execute(
        select(ProductList, User)
        .join(User, ProductList.owner_id == User.id)
        .where(ProductList.id == list_id)
    ).first()
    if row:
        lst, owner = row
        if user.is_admin or lst.owner_id == user.id or not owner.is_admin:
            return lst, owner
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List not found")
