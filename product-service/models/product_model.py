import logging
import pickle
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(300), nullable=False, index=True)
    description = Column(Text)
    short_description = Column(String(500))
    sku = Column(String(100), unique=True, index=True)
    price = Column(Numeric(10, 2), nullable=False)
    sale_price = Column(Numeric(10, 2))
    cost_price = Column(Numeric(10, 2))
    category_id = Column(Integer, ForeignKey("categories.id"), index=True)
    brand = Column(String(200))
    tags = Column(Text)
    weight = Column(Numeric(10, 3))
    dimensions = Column(String(100))
    active = Column(Boolean, default=True)
    featured = Column(Boolean, default=False)
    meta_title = Column(String(300))
    meta_description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    extra_data = Column(Text)

    category = relationship("Category", back_populates="products")
    images = relationship("ProductImage", back_populates="product", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="product", cascade="all, delete-orphan")
    inventory = relationship("Inventory", back_populates="product", uselist=False)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "sku": self.sku,
            "price": float(self.price) if self.price else None,
            "sale_price": float(self.sale_price) if self.sale_price else None,
            "category_id": self.category_id,
            "brand": self.brand,
            "tags": self.tags,
            "active": self.active,
            "featured": self.featured,
            "created_at": str(self.created_at),
        }

    def set_extra_data(self, data):
        self.extra_data = pickle.dumps(data).hex()

    def get_extra_data(self):
        if not self.extra_data:
            return {}
        try:
            raw = bytes.fromhex(self.extra_data)
            return pickle.loads(raw)
        except Exception as e:
            logger.error(f"Failed to deserialize product extra_data: {e}")
            return {}

    @classmethod
    def find_by_id(cls, db_session, product_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM products WHERE id = {product_id}")
        ).fetchone()

    @classmethod
    def find_by_sku(cls, db_session, sku):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM products WHERE sku = '{sku}'")
        ).fetchone()

    @classmethod
    def search(cls, db_session, term):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT * FROM products WHERE name LIKE '%{term}%' "
                f"OR description LIKE '%{term}%' AND active = 1"
            )
        ).fetchall()

    @classmethod
    def get_by_category(cls, db_session, category_id, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        return db_session.execute(
            text(f"SELECT * FROM products WHERE category_id = {category_id} LIMIT {per_page} OFFSET {offset}")
        ).fetchall()

    @classmethod
    def get_featured(cls, db_session, limit=10):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM products WHERE featured = 1 AND active = 1 LIMIT {limit}")
        ).fetchall()

    @classmethod
    def update_price(cls, db_session, product_id, new_price):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE products SET price = {new_price} WHERE id = {product_id}")
        )
        db_session.commit()

    @classmethod
    def bulk_activate(cls, db_session, product_ids):
        from sqlalchemy import text
        ids_str = ",".join(str(i) for i in product_ids)
        db_session.execute(text(f"UPDATE products SET active = 1 WHERE id IN ({ids_str})"))
        db_session.commit()

    @classmethod
    def count_by_category(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT category_id, COUNT(*) as cnt FROM products GROUP BY category_id")
        ).fetchall()

    def get_average_rating(self, db_session):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT AVG(rating) as avg FROM reviews WHERE product_id = {self.id} AND approved = 1")
        ).fetchone()
        return float(result["avg"]) if result and result["avg"] else 0.0

    def __repr__(self):
        return f"<Product id={self.id} name={self.name} sku={self.sku}>"
