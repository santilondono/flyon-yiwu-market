from datetime import datetime
from typing import Optional

from pydantic import BaseModel


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    is_admin: bool


class LoginOut(BaseModel):
    token: str
    user: UserOut


class ListItem(BaseModel):
    id: int
    name: str
    description: str
    folder_name: str
    owner_name: str
    product_count: int
    updated_at: Optional[str]


class ListDetail(BaseModel):
    id: int
    name: str
    description: str
    folder_name: str
    owner_id: int
    owner_name: str
    is_own: bool
    created_at: Optional[str]
    updated_at: Optional[str]


class ProductOut(BaseModel):
    id: int
    list_id: int
    store: str
    store_contact: str
    reference: str
    description: str
    measurement: str
    price: Optional[float]
    qty: Optional[int]
    cbm: Optional[float]
    material: str
    notes: str
    image_paths: str
    image_urls: list[str]
    first_image_url: str
    thumb_url: str
    image_count: int
    created_at: Optional[str]
    updated_at: Optional[str]


class ProductListItem(ProductOut):
    num: int


class ProductPage(BaseModel):
    items: list[ProductListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
