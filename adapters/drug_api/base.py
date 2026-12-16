from abc import ABC, abstractmethod

from schemas.drugs import DrugInfoOut


class BaseDrugAdapter(ABC):
    @abstractmethod
    async def search_drug(self, name: str, limit: int = 5) -> list[DrugInfoOut]:
        pass
