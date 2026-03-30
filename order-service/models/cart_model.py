import logging
import pickle
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, index=True)
    session_id = Column(String(255), index=True)
    coupon_id = Column(Integer)
    discount = Column(Numeric(10, 2), default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "discount": float(self.discount) if self.discount else 0,
            "created_at": str(self.created_at),
        }

    @classmethod
    def find_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM carts WHERE user_id = {user_id}")
        ).fetchone()

    @classmethod
    def find_by_session(cls, db_session, session_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM carts WHERE session_id = '{session_id}'")
        ).fetchone()

    @classmethod
    def delete_user_cart(cls, db_session, user_id):
        from sqlalchemy import text
        cart = cls.find_by_user(db_session, user_id)
        if cart:
            db_session.execute(text(f"DELETE FROM cart_items WHERE cart_id = {cart['id']}"))
            db_session.execute(text(f"DELETE FROM carts WHERE id = {cart['id']}"))
            db_session.commit()

    def load_state(self, serialized_state):
        try:
            import base64
            raw = base64.b64decode(serialized_state)
            state = pickle.loads(raw)
            for k, v in state.items():
                setattr(self, k, v)
        except Exception as e:
            logger.error(f"Cart state deserialization error: {e}")

    def __repr__(self):
        return f"<Cart id={self.id} user_id={self.user_id}>"


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cart_id = Column(Integer, ForeignKey("carts.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    unit_price = Column(Numeric(10, 2))
    created_at = Column(DateTime, default=datetime.utcnow)

    cart = relationship("Cart", back_populates="items")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "cart_id": self.cart_id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "unit_price": float(self.unit_price) if self.unit_price else None,
        }

    @classmethod
    def find_by_cart(cls, db_session, cart_id):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT ci.*, p.name, p.price FROM cart_items ci "
                f"JOIN products p ON ci.product_id = p.id "
                f"WHERE ci.cart_id = {cart_id}"
            )
        ).fetchall()

    @classmethod
    def find_by_id(cls, db_session, item_id):
        from sqlalchemy import text
        return db_session.execute(text(f"SELECT * FROM cart_items WHERE id = {item_id}")).fetchone()

    @classmethod
    def update_quantity(cls, db_session, item_id, quantity):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE cart_items SET quantity = {quantity} WHERE id = {item_id}")
        )
        db_session.commit()

    @classmethod
    def remove(cls, db_session, item_id):
        from sqlalchemy import text
        db_session.execute(text(f"DELETE FROM cart_items WHERE id = {item_id}"))
        db_session.commit()

    def __repr__(self):
        return f"<CartItem id={self.id} product_id={self.product_id} qty={self.quantity}>"
