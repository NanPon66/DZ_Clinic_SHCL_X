from fastapi import Depends

from adapters.drug_api.base import BaseDrugAdapter
from core.cache import CacheService
from core.depends import get_cache_service, get_drug_adapter
from schemas.drugs import DrugInfoOut

DRUG_SEARCH_CACHE_TTL_SECONDS = 3600


class DrugService:
    def __init__(
        self,
        adapter: BaseDrugAdapter = Depends(get_drug_adapter),
        cache: CacheService = Depends(get_cache_service),
    ) -> None:
        self.adapter = adapter
        self.cache = cache

    async def search_drugs(self, name: str, limit: int = 5) -> list[DrugInfoOut]:
        normalized = name.strip().lower()
        cache_key = f"drugs:search:{limit}:{normalized}"

        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return [DrugInfoOut.model_validate(item) for item in cached]

        items = await self.adapter.search_drug(name.strip(), limit=limit)
        await self.cache.set_json(
            cache_key,
            [item.model_dump() for item in items],
            ttl_seconds=DRUG_SEARCH_CACHE_TTL_SECONDS,
        )
        return items
