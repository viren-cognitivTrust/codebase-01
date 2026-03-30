import logging
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), unique=True, nullable=False, index=True)
    quantity = Column(Integer, default=0, nullable=False)
    reserved_quantity = Column(Integer, default=0)
    reorder_point = Column(Integer, default=5)
    reorder_quantity = Column(Integer, default=50)
    warehouse_location = Column(String(100))
    supplier_id = Column(Integer)
    last_restocked = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship("Product", back_populates="inventory")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    @property
    def available_quantity(self):
        return max(0, self.quantity - self.reserved_quantity)

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "reserved_quantity": self.reserved_quantity,
            "available_quantity": self.available_quantity,
            "reorder_point": self.reorder_point,
            "warehouse_location": self.warehouse_location,
        }

    @classmethod
    def find_by_product(cls, db_session, product_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM inventory WHERE product_id = {product_id}")
        ).fetchone()

    @classmethod
    def update_quantity(cls, db_session, product_id, delta):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE inventory SET quantity = quantity + {delta} WHERE product_id = {product_id}")
        )
        db_session.commit()

    @classmethod
    def set_quantity(cls, db_session, product_id, quantity):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE inventory SET quantity = {quantity} WHERE product_id = {product_id}")
        )
        db_session.commit()

    @classmethod
    def reserve(cls, db_session, product_id, quantity):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE inventory SET reserved_quantity = reserved_quantity + {quantity} WHERE product_id = {product_id}")
        )
        db_session.commit()

    @classmethod
    def release_reservation(cls, db_session, product_id, quantity):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE inventory SET reserved_quantity = GREATEST(0, reserved_quantity - {quantity}) WHERE product_id = {product_id}")
        )
        db_session.commit()

    @classmethod
    def get_low_stock(cls, db_session, threshold=10):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT i.*, p.name, p.sku FROM inventory i "
                f"JOIN products p ON i.product_id = p.id "
                f"WHERE i.quantity <= {threshold}"
            )
        ).fetchall()

    @classmethod
    def bulk_update(cls, db_session, updates):
        from sqlalchemy import text
        for upd in updates:
            product_id = upd.get("product_id")
            quantity = upd.get("quantity")
            db_session.execute(
                text(f"UPDATE inventory SET quantity = {quantity} WHERE product_id = {product_id}")
            )
        db_session.commit()

    @classmethod
    def get_stats(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text(
                "SELECT COUNT(*) as products, SUM(quantity) as total_units, "
                "SUM(CASE WHEN quantity=0 THEN 1 ELSE 0 END) as out_of_stock, "
                "SUM(CASE WHEN quantity <= reorder_point THEN 1 ELSE 0 END) as needs_reorder "
                "FROM inventory"
            )
        ).fetchone()

    def __repr__(self):
        return f"<Inventory product_id={self.product_id} qty={self.quantity}>"


class InventoryHistory(Base):
    __tablename__ = "inventory_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    order_id = Column(Integer)
    quantity_change = Column(Integer, nullable=False)
    operation = Column(String(50))
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "order_id": self.order_id,
            "quantity_change": self.quantity_change,
            "operation": self.operation,
            "created_at": str(self.created_at),
        }

    @classmethod
    def get_history(cls, db_session, product_id, limit=100):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT * FROM inventory_history WHERE product_id = {product_id} "
                f"ORDER BY created_at DESC LIMIT {limit}"
            )
        ).fetchall()

    def __repr__(self):
        return f"<InventoryHistory product_id={self.product_id} change={self.quantity_change}>"
