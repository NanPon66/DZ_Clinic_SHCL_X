from typing import Any

import httpx

from adapters.drug_api.base import BaseDrugAdapter
from core.config import settings
from core.exceptions import DrugNotFoundException, ExternalServiceException
from schemas.drugs import DrugInfoOut


def _first_str(value: Any) -> str | None:
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                stripped = item.strip()
                if stripped:
                    return stripped
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return None


class OpenFDADrugAdapter(BaseDrugAdapter):
    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url or settings.DRUG_API_BASE_URL
        self.timeout = timeout
        self.transport = transport

    async def search_drug(self, name: str, limit: int = 5) -> list[DrugInfoOut]:
        safe_name = " ".join(name.replace('"', "").split())
        if not safe_name:
            raise DrugNotFoundException(f"Препарат '{name}' не найден")

        params: dict[str, str | int] = {
            "search": f'openfda.brand_name:"{safe_name}" openfda.generic_name:"{safe_name}"',
            "limit": limit,
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                transport=self.transport,
            ) as client:
                response = await client.get(self.base_url, params=params)
        except httpx.HTTPError as exc:
            raise ExternalServiceException(f"Ошибка запроса к API лекарств: {exc}") from exc

        if response.status_code == 404:
            raise DrugNotFoundException(f"Препарат '{name}' не найден")
        if response.status_code >= 400:
            raise ExternalServiceException(
                f"Ошибка API лекарств: внешний сервис вернул HTTP {response.status_code}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ExternalServiceException(
                f"Ошибка API лекарств: некорректный JSON ({exc})"
            ) from exc

        if not isinstance(payload, dict):
            raise ExternalServiceException(
                "Ошибка API лекарств: неожиданный формат ответа"
            )

        results = payload.get("results")
        if not isinstance(results, list) or not results:
            raise DrugNotFoundException(f"Препарат '{name}' не найден")

        normalized = [self._normalize_item(item) for item in results if isinstance(item, dict)]
        if not normalized:
            raise DrugNotFoundException(f"Препарат '{name}' не найден")
        return normalized

    @staticmethod
    def _normalize_item(item: dict[str, Any]) -> DrugInfoOut:
        openfda = item.get("openfda")
        openfda_data = openfda if isinstance(openfda, dict) else {}
        return DrugInfoOut(
            brand_name=_first_str(openfda_data.get("brand_name")),
            generic_name=_first_str(openfda_data.get("generic_name")),
            manufacturer=_first_str(openfda_data.get("manufacturer_name")),
            indications=_first_str(item.get("indications_and_usage")),
            dosage=_first_str(item.get("dosage_and_administration")),
            warnings=_first_str(item.get("warnings")),
        )
