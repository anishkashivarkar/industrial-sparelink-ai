from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey
from sqlalchemy.orm import relationship

from backend.database import Base


# Supplier Table
class Supplier(Base):

    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    location = Column(String(150), nullable=False)

    email = Column(String(100), unique=True, nullable=False)

    phone = Column(String(15))


    # One supplier can have multiple spare parts
    spare_parts = relationship(
        "SparePart",
        back_populates="supplier"
    )


# Spare Parts Table
class SparePart(Base):

    __tablename__ = "spare_parts"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(150), nullable=False)

    part_number = Column(String(100), nullable=False)

    category = Column(String(100))

    description = Column(Text)

    quantity = Column(Integer, default=0)

    price = Column(Float)

    supplier_id = Column(
        Integer,
        ForeignKey("suppliers.id"),
        nullable=False
    )
    image_path = Column(String(300), nullable=True)
    


    # Connect spare part with its supplier
    supplier = relationship(
        "Supplier",
        back_populates="spare_parts"
    )