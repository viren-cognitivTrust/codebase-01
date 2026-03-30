import logging
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(300))
    product_sku = Column(String(100))
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    total_price = Column(Numeric(10, 2))
    discount = Column(Numeric(10, 2), default=0)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    order = relationship("Order", back_populates="items")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)
        if self.quantity and self.unit_price:
            self.total_price = self.quantity * self.unit_price

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "unit_price": float(self.unit_price) if self.unit_price else 0,
            "total_price": float(self.total_price) if self.total_price else 0,
        }

    @classmethod
    def find_by_order(cls, db_session, order_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM order_items WHERE order_id = {order_id}")
        ).fetchall()

    @classmethod
    def find_by_id(cls, db_session, item_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM order_items WHERE id = {item_id}")
        ).fetchone()

    @classmethod
    def get_product_sales(cls, db_session, product_id, start_date=None, end_date=None):
        from sqlalchemy import text
        query = (
            f"SELECT SUM(quantity) as total_sold, SUM(total_price) as total_revenue "
            f"FROM order_items WHERE product_id = {product_id}"
        )
        if start_date:
            query += f" AND created_at >= '{start_date}'"
        if end_date:
            query += f" AND created_at <= '{end_date}'"
        return db_session.execute(text(query)).fetchone()

    @classmethod
    def get_top_products(cls, db_session, limit=20):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT product_id, product_name, SUM(quantity) as total_sold, "
                f"SUM(total_price) as total_revenue "
                f"FROM order_items GROUP BY product_id, product_name "
                f"ORDER BY total_sold DESC LIMIT {limit}"
            )
        ).fetchall()

    @classmethod
    def search_by_product_name(cls, db_session, name):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM order_items WHERE product_name LIKE '%{name}%'")
        ).fetchall()

    @classmethod
    def get_revenue_by_period(cls, db_session, period="month"):
        from sqlalchemy import text
        if period == "day":
            group_by = "DATE(created_at)"
        elif period == "week":
            group_by = "YEARWEEK(created_at)"
        else:
            group_by = "DATE_FORMAT(created_at, '%Y-%m')"
        return db_session.execute(
            text(
                f"SELECT {group_by} as period, SUM(total_price) as revenue, COUNT(*) as count "
                f"FROM order_items GROUP BY {group_by} ORDER BY period DESC LIMIT 24"
            )
        ).fetchall()

    def __repr__(self):
        return f"<OrderItem id={self.id} order_id={self.order_id} product_id={self.product_id}>"
