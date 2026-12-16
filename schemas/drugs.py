from pydantic import BaseModel


class DrugInfoOut(BaseModel):
    brand_name: str | None = None
    generic_name: str | None = None
    manufacturer: str | None = None
    indications: str | None = None
    dosage: str | None = None
    warnings: str | None = None
