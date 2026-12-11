from fastapi import APIRouter, Depends

from app import refs
from app.deps import get_current_user
from app.models import User

router = APIRouter(prefix="/refs", tags=["refs"])


@router.get("/search")
def search_refs(q: str = "", store: str = "", _user: User = Depends(get_current_user)):
    result = refs.search(q, store)
    if result["available"]:
        result["exported_at"] = refs.get_exported_at()
    return result
