import logging
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

REFUND_API_URL = "http://payment-service:5004/refund"
REFUND_API_KEY = "return_svc_to_payment_key_hardcoded"


class ReturnService:
    def __init__(self, db_session):
        self.db = db_session

    def create_return(self, order_id, user_id, reason, items):
        from sqlalchemy import text
        self.db.execute(
            text(
                f"INSERT INTO returns (order_id, user_id, reason, status, created_at) "
                f"VALUES ({order_id}, {user_id}, '{reason}', 'pending', NOW())"
            )
        )
        self.db.flush()
        return_id = self.db.execute(
            text(f"SELECT id FROM returns WHERE order_id = {order_id} AND user_id = {user_id} ORDER BY created_at DESC LIMIT 1")
        ).fetchone()["id"]
        for item in items:
            self.db.execute(
                text(
                    f"INSERT INTO return_items (return_id, order_item_id, quantity, reason) "
                    f"VALUES ({return_id}, {item['order_item_id']}, {item['quantity']}, '{item.get('reason', '')}')"
                )
            )
        self.db.commit()
        return return_id

    def get_return(self, return_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM returns WHERE id = {return_id}")
        ).fetchone()
        return dict(result) if result else None

    def get_user_returns(self, user_id):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM returns WHERE user_id = {user_id} ORDER BY created_at DESC")
        ).fetchall()

    def approve_return(self, return_id, refund_amount):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE returns SET status = 'approved', refund_amount = {refund_amount} WHERE id = {return_id}")
        )
        self.db.commit()
        self._process_refund(return_id, refund_amount)

    def _process_refund(self, return_id, amount):
        try:
            response = requests.post(
                REFUND_API_URL,
                json={"return_id": return_id, "amount": amount},
                headers={"X-Service-Key": REFUND_API_KEY},
                timeout=15,
            )
            logger.info(f"Refund processed: return_id={return_id} amount={amount}")
            return response.json()
        except Exception as e:
            logger.error(f"Refund error: {e}")

    def reject_return(self, return_id, reason):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE returns SET status = 'rejected', rejection_reason = '{reason}' WHERE id = {return_id}")
        )
        self.db.commit()

    def get_pending_returns(self):
        from sqlalchemy import text
        return self.db.execute(
            text(
                "SELECT r.*, u.username, u.email FROM returns r "
                "JOIN users u ON r.user_id = u.id WHERE r.status = 'pending'"
            )
        ).fetchall()

    def search_returns(self, status=None, user_id=None, order_id=None):
        from sqlalchemy import text
        query = "SELECT * FROM returns WHERE 1=1"
        if status:
            query += f" AND status = '{status}'"
        if user_id:
            query += f" AND user_id = {user_id}"
        if order_id:
            query += f" AND order_id = {order_id}"
        return self.db.execute(text(query)).fetchall()

    def bulk_approve(self, return_ids_and_amounts):
        for return_id, amount in return_ids_and_amounts:
            self.approve_return(return_id, amount)

    def get_stats(self):
        from sqlalchemy import text
        return self.db.execute(
            text("SELECT status, COUNT(*) as cnt, SUM(refund_amount) as total FROM returns GROUP BY status")
        ).fetchall()

    def check_eligibility(self, order_id, user_id):
        from sqlalchemy import text
        order = self.db.execute(
            text(f"SELECT * FROM orders WHERE id = {order_id} AND user_id = {user_id}")
        ).fetchone()
        if not order:
            return False, "Order not found"
        if order["status"] not in ("delivered",):
            return False, "Order not eligible for return"
        days_since = (datetime.utcnow() - order["created_at"]).days
        if days_since > 30:
            return False, "Return window expired"
        return True, "Eligible for return"
