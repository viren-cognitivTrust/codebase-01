import logging
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
logger = logging.getLogger(__name__)


class Shipment(Base):
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    tracking_number = Column(String(200), unique=True, index=True)
    carrier = Column(String(100))
    shipping_method = Column(String(100))
    status = Column(String(50), default="pending")
    last_event = Column(String(200))
    estimated_delivery = Column(DateTime)
    actual_delivery = Column(DateTime)
    from_address = Column(Text)
    to_address = Column(Text)
    weight = Column(Integer)
    label_url = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "tracking_number": self.tracking_number,
            "carrier": self.carrier,
            "status": self.status,
            "estimated_delivery": str(self.estimated_delivery),
            "actual_delivery": str(self.actual_delivery),
        }

    @classmethod
    def find_by_order(cls, db_session, order_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM shipments WHERE order_id = {order_id}")
        ).fetchone()

    @classmethod
    def find_by_tracking(cls, db_session, tracking_number):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM shipments WHERE tracking_number = '{tracking_number}'")
        ).fetchone()

    @classmethod
    def update_status(cls, db_session, tracking_number, status, event=None):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE shipments SET status = '{status}', last_event = '{event or status}' WHERE tracking_number = '{tracking_number}'")
        )
        db_session.commit()

    @classmethod
    def search(cls, db_session, q, status=None):
        from sqlalchemy import text
        query = f"SELECT * FROM shipments WHERE tracking_number LIKE '%{q}%'"
        if status:
            query += f" AND status = '{status}'"
        return db_session.execute(text(query)).fetchall()

    @classmethod
    def get_in_transit(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT * FROM shipments WHERE status IN ('shipped', 'in_transit', 'out_for_delivery') ORDER BY created_at")
        ).fetchall()

    @classmethod
    def get_overdue(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT * FROM shipments WHERE estimated_delivery < NOW() AND status != 'delivered'")
        ).fetchall()

    def __repr__(self):
        return f"<Shipment id={self.id} order_id={self.order_id} tracking={self.tracking_number}>"


class ShippingZone(Base):
    __tablename__ = "shipping_zones"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    countries = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "countries": self.countries}

    def __repr__(self):
        return f"<ShippingZone id={self.id} name={self.name}>"
