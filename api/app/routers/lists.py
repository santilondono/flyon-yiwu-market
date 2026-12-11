from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.access import get_visible_list
from app.db import get_db
from app.deps import get_current_user
from app.models import Product, ProductList, User
from app.schemas import ListDetail, ListItem, iso

router = APIRouter(prefix="/lists", tags=["lists"])


@router.get("", response_model=list[ListItem])
def get_lists(
    scope: Literal["mine", "all"] = Query("mine"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    counts = (
        select(Product.list_id, func.count(Product.id).label("n"))
        .group_by(Product.list_id)
        .subquery()
    )
    stmt = (
        select(ProductList, User.name, func.coalesce(counts.c.n, 0))
        .join(User, ProductList.owner_id == User.id)
        .outerjoin(counts, counts.c.list_id == ProductList.id)
        .order_by(ProductList.updated_at.desc())
    )
    if scope == "mine":
        stmt = stmt.where(ProductList.owner_id == user.id)
    elif not user.is_admin:
        # Igual que _do_load_all_lists: el no-admin no ve las propias ni las de admins.
        stmt = stmt.where(ProductList.owner_id != user.id, User.is_admin == False)  # noqa: E712

    return [
        ListItem(
            id=lst.id,
            name=lst.name,
            description=lst.description or "",
            folder_name=lst.folder_name or "",
            owner_name=owner_name,
            product_count=n,
            updated_at=iso(lst.updated_at),
        )
        for lst, owner_name, n in db.execute(stmt).all()
    ]


@router.get("/{list_id}", response_model=ListDetail)
def get_list(list_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lst, owner = get_visible_list(db, list_id, user)
    return ListDetail(
        id=lst.id,
        name=lst.name,
        description=lst.description or "",
        folder_name=lst.folder_name or "",
        owner_id=lst.owner_id,
        owner_name=owner.name,
        is_own=lst.owner_id == user.id,
        created_at=iso(lst.created_at),
        updated_at=iso(lst.updated_at),
    )
