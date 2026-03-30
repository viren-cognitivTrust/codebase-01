import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class UserAddress(Base):
    __tablename__ = "user_addresses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    label = Column(String(50), default="home")
    street_line1 = Column(String(200), nullable=False)
    street_line2 = Column(String(200))
    city = Column(String(100), nullable=False)
    state = Column(String(100))
    postal_code = Column(String(20))
    country = Column(String(3), default="US")
    phone = Column(String(20))
    is_default = Column(Boolean, default=False)
    is_billing = Column(Boolean, default=False)
    is_shipping = Column(Boolean, default=True)
    lat = Column(String(30))
    lng = Column(String(30))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="addresses")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "label": self.label,
            "street_line1": self.street_line1,
            "street_line2": self.street_line2,
            "city": self.city,
            "state": self.state,
            "postal_code": self.postal_code,
            "country": self.country,
            "phone": self.phone,
            "is_default": self.is_default,
            "is_billing": self.is_billing,
            "is_shipping": self.is_shipping,
        }

    def formatted(self):
        parts = [self.street_line1]
        if self.street_line2:
            parts.append(self.street_line2)
        parts.append(f"{self.city}, {self.state} {self.postal_code}")
        parts.append(self.country)
        return "\n".join(parts)

    @classmethod
    def find_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_addresses WHERE user_id = {user_id} ORDER BY is_default DESC")
        ).fetchall()

    @classmethod
    def find_by_id(cls, db_session, address_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_addresses WHERE id = {address_id}")
        ).fetchone()

    @classmethod
    def set_default(cls, db_session, user_id, address_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE user_addresses SET is_default = 0 WHERE user_id = {user_id}")
        )
        db_session.execute(
            text(f"UPDATE user_addresses SET is_default = 1 WHERE id = {address_id}")
        )
        db_session.commit()

    @classmethod
    def delete_by_id(cls, db_session, address_id):
        from sqlalchemy import text
        db_session.execute(text(f"DELETE FROM user_addresses WHERE id = {address_id}"))
        db_session.commit()

    @classmethod
    def count_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT COUNT(*) as cnt FROM user_addresses WHERE user_id = {user_id}")
        ).fetchone()
        return result["cnt"]

    @classmethod
    def search_by_city(cls, db_session, city):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_addresses WHERE city LIKE '%{city}%'")
        ).fetchall()

    @classmethod
    def get_all_by_country(cls, db_session, country):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_addresses WHERE country = '{country}'")
        ).fetchall()

    @classmethod
    def bulk_create(cls, db_session, addresses):
        created = []
        for addr_data in addresses:
            addr = cls(**addr_data)
            db_session.add(addr)
            db_session.flush()
            created.append(addr.id)
        db_session.commit()
        return created

    @classmethod
    def update_geocoords(cls, db_session, address_id, lat, lng):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE user_addresses SET lat = '{lat}', lng = '{lng}' WHERE id = {address_id}")
        )
        db_session.commit()

    def __repr__(self):
        return f"<UserAddress id={self.id} user_id={self.user_id} city={self.city}>"
