from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.access import get_visible_list
from app.db import get_db
from app.deps import get_current_user
from app.images import get_image_url, parse_image_paths
from app.models import Product, User
from app.schemas import ProductListItem, ProductOut, ProductPage, iso

router = APIRouter(tags=["products"])


def product_dict(p: Product) -> dict:
    """Equivalente a ProductState._to_dict, con números como número/null."""
    image_urls = [get_image_url(fp) for fp in parse_image_paths(p.image_paths)]
    first = image_urls[0] if image_urls else ""
    return {
        "id": p.id,
        "list_id": p.list_id,
        "store": p.store or "",
        "store_contact": p.store_contact or "",
        "reference": p.reference or "",
        "description": p.description or "",
        "measurement": p.measurement or "",
        "price": p.price,
        "qty": p.qty,
        "cbm": p.cbm,
        "material": p.material or "",
        "notes": p.notes or "",
        "image_paths": p.image_paths or "",
        "image_urls": image_urls,
        "first_image_url": first,
        "thumb_url": first,
        "image_count": len(image_urls),
        "created_at": iso(p.created_at),
        "updated_at": iso(p.updated_at),
    }


@router.get("/lists/{list_id}/products", response_model=ProductPage)
def list_products(
    list_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    q: str = Query(""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_visible_list(db, list_id, user)

    where = [Product.list_id == list_id]
    # Igual que _refresh_page: q.strip().upper() contenido en reference.upper() o store.upper()
    needle = q.strip().upper()
    if needle:
        where.append(
            or_(
                func.instr(func.upper(func.coalesce(Product.reference, "")), needle) > 0,
                func.instr(func.upper(func.coalesce(Product.store, "")), needle) > 0,
            )
        )

    total = db.execute(select(func.count(Product.id)).where(*where)).scalar_one()
    offset = (page - 1) * page_size
    rows = db.execute(
        select(Product)
        .where(*where)
        .order_by(Product.created_at.asc(), Product.id.asc())
        .offset(offset)
        .limit(page_size)
    ).scalars().all()

    items = [ProductListItem(num=offset + i + 1, **product_dict(p)) for i, p in enumerate(rows)]
    return ProductPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    try:
        get_visible_list(db, p.list_id, user)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductOut(**product_dict(p))
