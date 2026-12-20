from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# Supplier Input Schema
class SupplierCreate(BaseModel):

    name: str
    location: str
    email: str
    phone: Optional[str] = None

    @field_validator("name", "location", "email")
    @classmethod
    def strip_and_require(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def strip_optional_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


# Supplier Response Schema
class SupplierResponse(SupplierCreate):

    id: int

    model_config = ConfigDict(from_attributes=True)


# Spare Part Input Schema
class SparePartCreate(BaseModel):

    name: str
    part_number: str
    category: Optional[str] = None
    description: Optional[str] = None
    quantity: int = Field(ge=0)
    price: Optional[float] = Field(default=None, ge=0)
    supplier_id: int
    image_path: Optional[str] = None

    @field_validator("name", "part_number")
    @classmethod
    def strip_and_require(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("category", "description", "image_path")
    @classmethod
    def strip_optional(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


# Spare Part Response Schema
class SparePartResponse(SparePartCreate):

    id: int

    model_config = ConfigDict(from_attributes=True)
