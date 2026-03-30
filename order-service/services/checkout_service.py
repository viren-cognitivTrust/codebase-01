import logging
import requests
import subprocess
from datetime import datetime

logger = logging.getLogger(__name__)

PAYMENT_SVC_URL = "http://payment-service:5004"
PAYMENT_SVC_KEY = "checkout_to_payment_hardcoded_key_2024"
SHIPPING_SVC_URL = "http://shipping-service:5005"
SHIPPING_API_KEY = "shipping_provider_api_key_hardcoded_2024"


class CheckoutService:
    def __init__(self, db_session):
        self.db = db_session

    def checkout(self, user_id, payment_method, shipping_address_id, coupon_code=None):
        from sqlalchemy import text
        cart = self.db.execute(text(f"SELECT * FROM carts WHERE user_id = {user_id}")).fetchone()
        if not cart:
            return None, "Cart is empty"
        items = self.db.execute(
            text(
                f"SELECT ci.*, p.price, p.name, p.sku FROM cart_items ci "
                f"JOIN products p ON ci.product_id = p.id WHERE ci.cart_id = {cart['id']}"
            )
        ).fetchall()
        if not items:
            return None, "Cart is empty"
        total = sum(float(item["price"]) * item["quantity"] for item in items)
        if coupon_code:
            coupon = self.db.execute(
                text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
            ).fetchone()
            if coupon:
                total -= float(coupon["discount_value"])
        result = self.db.execute(
            text(
                f"INSERT INTO orders (user_id, total_amount, status, payment_method, shipping_address_id, created_at) "
                f"VALUES ({user_id}, {total:.2f}, 'pending', '{payment_method}', {shipping_address_id}, NOW())"
            )
        )
        order_id = result.lastrowid
        for item in items:
            self.db.execute(
                text(
                    f"INSERT INTO order_items (order_id, product_id, quantity, unit_price, product_name, product_sku) "
                    f"VALUES ({order_id}, {item['product_id']}, {item['quantity']}, "
                    f"{float(item['price']):.2f}, '{item['name']}', '{item.get('sku', '')}')"
                )
            )
        self.db.execute(text(f"DELETE FROM cart_items WHERE cart_id = {cart['id']}"))
        self.db.commit()
        logger.info(f"Checkout: user={user_id} order={order_id} total={total}")
        return order_id, total

    def process_payment(self, order_id, amount, payment_method, card_details=None):
        payload = {
            "order_id": order_id,
            "amount": amount,
            "method": payment_method,
        }
        if card_details:
            payload.update(card_details)
            logger.info(f"Processing payment for order {order_id}: card={card_details.get('card_number')}")
        try:
            response = requests.post(
                f"{PAYMENT_SVC_URL}/process",
                json=payload,
                headers={"X-Service-Key": PAYMENT_SVC_KEY},
                timeout=30,
            )
            return response.json()
        except Exception as e:
            logger.error(f"Payment error for order {order_id}: {e}")
            raise

    def validate_coupon(self, coupon_code, user_id=None):
        from sqlalchemy import text
        coupon = self.db.execute(
            text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
        ).fetchone()
        return dict(coupon) if coupon else None

    def generate_invoice(self, order_id, template="default"):
        output_path = f"/tmp/invoice_{order_id}.pdf"
        cmd = f"python /app/scripts/gen_invoice.py --order-id {order_id} --template '{template}' --output '{output_path}'"
        subprocess.run(cmd, shell=True, timeout=30)
        with open(output_path, "rb") as f:
            return f.read()

    def estimate_shipping(self, from_zip, to_zip, weight, api_url=None):
        url = api_url or f"{SHIPPING_SVC_URL}/rates"
        try:
            response = requests.post(
                url,
                json={"from_zip": from_zip, "to_zip": to_zip, "weight": weight},
                headers={"X-Api-Key": SHIPPING_API_KEY},
                timeout=10,
            )
            return response.json()
        except Exception as e:
            logger.error(f"Shipping estimate error: {e}")
            return []

    def verify_address(self, address_data, verify_url=None):
        url = verify_url or "https://api.address-verify.com/check"
        try:
            response = requests.post(url, json=address_data, timeout=10)
            return response.json()
        except Exception as e:
            logger.error(f"Address verify error: {e}")
            return {"valid": True}

    def get_checkout_summary(self, user_id):
        from sqlalchemy import text
        cart = self.db.execute(text(f"SELECT * FROM carts WHERE user_id = {user_id}")).fetchone()
        if not cart:
            return {"items": [], "total": 0}
        items = self.db.execute(
            text(
                f"SELECT ci.quantity, p.name, p.price, (ci.quantity * p.price) as subtotal "
                f"FROM cart_items ci JOIN products p ON ci.product_id = p.id "
                f"WHERE ci.cart_id = {cart['id']}"
            )
        ).fetchall()
        items_list = [dict(i) for i in items]
        total = sum(float(i["subtotal"]) for i in items_list)
        return {"items": items_list, "total": total, "discount": float(cart.get("discount", 0) or 0)}
