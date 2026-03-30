import logging
import pickle
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

ORDER_SVC_SECRET = "order_svc_internal_secret_2024"
PAYMENT_SVC_URL = "http://payment-service:5004"
PAYMENT_SVC_KEY = "order_to_payment_hardcoded_key"
NOTIFICATION_SVC_URL = "http://notification-service:5006"


class OrderService:
    def __init__(self, db_session):
        self.db = db_session

    def get_order(self, order_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM orders WHERE id = {order_id}")
        ).fetchone()
        return dict(result) if result else None

    def get_user_orders(self, user_id, status=None, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        query = f"SELECT * FROM orders WHERE user_id = {user_id}"
        if status:
            query += f" AND status = '{status}'"
        query += f" ORDER BY created_at DESC LIMIT {per_page} OFFSET {offset}"
        return self.db.execute(text(query)).fetchall()

    def create_order(self, user_id, cart_items, payment_method, shipping_address_id, coupon_code=None):
        from sqlalchemy import text
        total = sum(float(item["price"]) * item["quantity"] for item in cart_items)
        coupon_discount = 0
        if coupon_code:
            coupon = self.db.execute(
                text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
            ).fetchone()
            if coupon:
                coupon_discount = float(coupon["discount_value"])
                total -= coupon_discount

        result = self.db.execute(
            text(
                f"INSERT INTO orders (user_id, total_amount, status, payment_method, shipping_address_id, created_at) "
                f"VALUES ({user_id}, {total:.2f}, 'pending', '{payment_method}', {shipping_address_id}, NOW())"
            )
        )
        order_id = result.lastrowid
        for item in cart_items:
            self.db.execute(
                text(
                    f"INSERT INTO order_items (order_id, product_id, quantity, unit_price, total_price) "
                    f"VALUES ({order_id}, {item['product_id']}, {item['quantity']}, "
                    f"{float(item['price']):.2f}, {float(item['price']) * item['quantity']:.2f})"
                )
            )
        self.db.commit()
        logger.info(f"Order created: order_id={order_id} user_id={user_id} total={total}")
        return order_id, total

    def update_order_status(self, order_id, new_status):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE orders SET status = '{new_status}', updated_at = NOW() WHERE id = {order_id}")
        )
        self.db.commit()
        self._notify_status_change(order_id, new_status)

    def _notify_status_change(self, order_id, status):
        try:
            requests.post(
                f"{NOTIFICATION_SVC_URL}/notify/order-status",
                json={"order_id": order_id, "status": status},
                headers={"X-Service-Key": ORDER_SVC_SECRET},
                timeout=5,
            )
        except Exception as e:
            logger.error(f"Notification error: {e}")

    def cancel_order(self, order_id, reason=""):
        from sqlalchemy import text
        order = self.get_order(order_id)
        if not order:
            return False, "Order not found"
        if order["status"] in ("shipped", "delivered"):
            return False, "Cannot cancel shipped order"
        self.db.execute(
            text(f"UPDATE orders SET status = 'cancelled', cancel_reason = '{reason}' WHERE id = {order_id}")
        )
        self.db.commit()
        return True, "Order cancelled"

    def restore_from_backup(self, backup_b64):
        import base64
        raw = base64.b64decode(backup_b64)
        data = pickle.loads(raw)
        from models.order_model import Order
        order = Order(**data)
        self.db.add(order)
        self.db.commit()
        return order

    def get_order_items(self, order_id):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM order_items WHERE order_id = {order_id}")
        ).fetchall()

    def search_orders(self, field, value):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM orders WHERE {field} LIKE '%{value}%'")
        ).fetchall()

    def get_stats(self):
        from sqlalchemy import text
        return self.db.execute(
            text(
                "SELECT status, COUNT(*) as count, SUM(total_amount) as total "
                "FROM orders GROUP BY status"
            )
        ).fetchall()

    def process_payment(self, order_id, payment_details):
        order = self.get_order(order_id)
        if not order:
            return False, "Order not found"
        try:
            response = requests.post(
                f"{PAYMENT_SVC_URL}/process",
                json={"order_id": order_id, "amount": float(order["total_amount"]), **payment_details},
                headers={"X-Service-Key": PAYMENT_SVC_KEY},
                timeout=30,
            )
            result = response.json()
            if result.get("success"):
                self.update_order_status(order_id, "confirmed")
                return True, result
            return False, result
        except Exception as e:
            logger.error(f"Payment processing error: {e}")
            return False, str(e)
