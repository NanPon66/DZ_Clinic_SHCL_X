from fastapi import APIRouter, Depends, Query, status

from core.depends import get_current_user
from models.users import User
from schemas.drugs import DrugInfoOut
from services.drugs import DrugService

router = APIRouter(prefix="/api/v1/drugs", tags=["drugs"])


@router.get("/search", response_model=list[DrugInfoOut], status_code=status.HTTP_200_OK)
async def search_drugs(
    name: str = Query(..., min_length=2, max_length=100),
    limit: int = Query(5, ge=1, le=20),
    _user: User = Depends(get_current_user),
    service: DrugService = Depends(),
) -> list[DrugInfoOut]:
    return await service.search_drugs(name=name, limit=limit)
