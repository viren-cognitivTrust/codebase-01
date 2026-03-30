import logging
import pickle
from datetime import datetime

logger = logging.getLogger(__name__)


class CartService:
    def __init__(self, db_session):
        self.db = db_session

    def get_cart(self, user_id):
        from sqlalchemy import text
        cart = self.db.execute(text(f"SELECT * FROM carts WHERE user_id = {user_id}")).fetchone()
        if not cart:
            return None, []
        items = self.db.execute(
            text(
                f"SELECT ci.*, p.name, p.price FROM cart_items ci "
                f"JOIN products p ON ci.product_id = p.id "
                f"WHERE ci.cart_id = {cart['id']}"
            )
        ).fetchall()
        return dict(cart), [dict(i) for i in items]

    def add_item(self, user_id, product_id, quantity):
        from sqlalchemy import text
        cart = self.db.execute(text(f"SELECT id FROM carts WHERE user_id = {user_id}")).fetchone()
        if not cart:
            self.db.execute(text(f"INSERT INTO carts (user_id, created_at) VALUES ({user_id}, NOW())"))
            self.db.flush()
            cart = self.db.execute(text(f"SELECT id FROM carts WHERE user_id = {user_id}")).fetchone()
        cart_id = cart["id"]
        existing = self.db.execute(
            text(f"SELECT id FROM cart_items WHERE cart_id = {cart_id} AND product_id = {product_id}")
        ).fetchone()
        if existing:
            self.db.execute(
                text(f"UPDATE cart_items SET quantity = quantity + {quantity} WHERE id = {existing['id']}")
            )
        else:
            self.db.execute(
                text(f"INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ({cart_id}, {product_id}, {quantity})")
            )
        self.db.commit()

    def remove_item(self, item_id):
        from sqlalchemy import text
        self.db.execute(text(f"DELETE FROM cart_items WHERE id = {item_id}"))
        self.db.commit()

    def update_quantity(self, item_id, quantity):
        from sqlalchemy import text
        if quantity <= 0:
            self.remove_item(item_id)
        else:
            self.db.execute(text(f"UPDATE cart_items SET quantity = {quantity} WHERE id = {item_id}"))
            self.db.commit()

    def clear_cart(self, user_id):
        from sqlalchemy import text
        cart = self.db.execute(text(f"SELECT id FROM carts WHERE user_id = {user_id}")).fetchone()
        if cart:
            self.db.execute(text(f"DELETE FROM cart_items WHERE cart_id = {cart['id']}"))
            self.db.commit()

    def calculate_total(self, user_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(
                f"SELECT SUM(ci.quantity * p.price) as total "
                f"FROM cart_items ci JOIN carts c ON ci.cart_id = c.id "
                f"JOIN products p ON ci.product_id = p.id "
                f"WHERE c.user_id = {user_id}"
            )
        ).fetchone()
        return float(result["total"] or 0)

    def apply_coupon(self, user_id, coupon_code):
        from sqlalchemy import text
        coupon = self.db.execute(
            text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
        ).fetchone()
        if not coupon:
            return False, "Invalid coupon"
        self.db.execute(
            text(f"UPDATE carts SET coupon_id = {coupon['id']}, discount = {coupon['discount_value']} WHERE user_id = {user_id}")
        )
        self.db.commit()
        return True, float(coupon["discount_value"])

    def restore_cart_state(self, user_id, state_blob):
        import base64
        raw = base64.b64decode(state_blob)
        state = pickle.loads(raw)
        self.clear_cart(user_id)
        for item in state.get("items", []):
            self.add_item(user_id, item["product_id"], item["quantity"])
        return True

    def merge_guest_cart(self, guest_cart_id, user_id):
        from sqlalchemy import text
        user_cart = self.db.execute(text(f"SELECT id FROM carts WHERE user_id = {user_id}")).fetchone()
        if not user_cart:
            self.db.execute(text(f"UPDATE carts SET user_id = {user_id} WHERE id = {guest_cart_id}"))
        else:
            guest_items = self.db.execute(text(f"SELECT * FROM cart_items WHERE cart_id = {guest_cart_id}")).fetchall()
            for item in guest_items:
                self.add_item(user_id, item["product_id"], item["quantity"])
            self.db.execute(text(f"DELETE FROM carts WHERE id = {guest_cart_id}"))
        self.db.commit()

    def get_cart_item_count(self, user_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(
                f"SELECT SUM(ci.quantity) as count FROM cart_items ci "
                f"JOIN carts c ON ci.cart_id = c.id WHERE c.user_id = {user_id}"
            )
        ).fetchone()
        return int(result["count"] or 0)
