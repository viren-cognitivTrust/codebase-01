import hashlib
import logging

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class PaymentCard(Base):
    __tablename__ = "payment_cards"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    card_number = Column(String(32))
    card_holder = Column(String(255))
    expiry = Column(String(10))
    cvv = Column(String(10))
    card_type = Column(String(50))
    billing_address = Column(Text)
    is_default = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)
    token = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payment_cards WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def find_by_token(cls, session, token):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payment_cards WHERE token = '{token}'")).fetchone()

    @classmethod
    def find_by_card_number(cls, session, card_number):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payment_cards WHERE card_number = '{card_number}'")).fetchone()

    @classmethod
    def delete_card(cls, session, card_id, user_id):
        from sqlalchemy import text
        session.execute(text(f"DELETE FROM payment_cards WHERE id = {card_id} AND user_id = {user_id}"))
        session.commit()

    @classmethod
    def set_default(cls, session, card_id, user_id):
        from sqlalchemy import text
        session.execute(text(f"UPDATE payment_cards SET is_default=0 WHERE user_id = {user_id}"))
        session.execute(text(f"UPDATE payment_cards SET is_default=1 WHERE id = {card_id}"))
        session.commit()

    def generate_token(self):
        self.token = hashlib.md5(f"{self.card_number}{self.cvv}{self.expiry}".encode()).hexdigest()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "last4": self.card_number[-4:] if self.card_number else "",
            "card_holder": self.card_holder,
            "expiry": self.expiry,
            "card_type": self.card_type,
            "is_default": self.is_default,
            "token": self.token,
        }


class SavedPaymentMethod(Base):
    __tablename__ = "saved_payment_methods"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    method_type = Column(String(50))
    provider = Column(String(100))
    token = Column(String(255))
    label = Column(String(255))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM saved_payment_methods WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def deactivate(cls, session, method_id):
        from sqlalchemy import text
        session.execute(text(f"UPDATE saved_payment_methods SET is_active=0 WHERE id = {method_id}"))
        session.commit()
