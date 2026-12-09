from sqlalchemy import Column, Integer, String, Text, Numeric, Boolean, ForeignKey
from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"))
    name = Column(String(150), nullable=False)
    sku = Column(String(50), unique=True, nullable=False)
    description = Column(Text)
    price = Column(Numeric(10, 2), nullable=False)
    weight = Column(String(30))
    image_url = Column(String(500))
    is_active = Column(Boolean, default=True)
