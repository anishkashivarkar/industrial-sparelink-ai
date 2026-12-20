from pydantic import BaseModel, ConfigDict
from typing import Optional


# Supplier Input Schema
class SupplierCreate(BaseModel):

    name: str
    location: str
    email: str
    phone: Optional[str] = None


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
    quantity: int
    price: Optional[float] = None
    supplier_id: int
    image_path: Optional[str] = None


# Spare Part Response Schema
class SparePartResponse(SparePartCreate):

    id: int

    model_config = ConfigDict(from_attributes=True)
