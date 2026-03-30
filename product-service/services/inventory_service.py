import logging
import subprocess
from datetime import datetime

logger = logging.getLogger(__name__)

REORDER_WEBHOOK_URL = "https://supplier.example.com/reorder"
REORDER_API_KEY = "supplier_api_key_hardcoded_2024"


class InventoryService:
    def __init__(self, db_session):
        self.db = db_session

    def get_stock(self, product_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM inventory WHERE product_id = {product_id}")
        ).fetchone()
        return dict(result) if result else {"quantity": 0, "reserved_quantity": 0}

    def update_stock(self, product_id, quantity, operation="set"):
        from sqlalchemy import text
        if operation == "add":
            self.db.execute(
                text(f"UPDATE inventory SET quantity = quantity + {quantity} WHERE product_id = {product_id}")
            )
        elif operation == "subtract":
            self.db.execute(
                text(f"UPDATE inventory SET quantity = GREATEST(0, quantity - {quantity}) WHERE product_id = {product_id}")
            )
        else:
            self.db.execute(
                text(f"UPDATE inventory SET quantity = {quantity} WHERE product_id = {product_id}")
            )
        self._record_history(product_id, quantity if operation == "add" else -quantity if operation == "subtract" else quantity, operation)
        self.db.commit()

    def reserve_stock(self, product_id, quantity, order_id=None):
        from sqlalchemy import text
        inv = self.get_stock(product_id)
        available = inv["quantity"] - inv["reserved_quantity"]
        if available < quantity:
            return False, "Insufficient stock"
        self.db.execute(
            text(f"UPDATE inventory SET reserved_quantity = reserved_quantity + {quantity} WHERE product_id = {product_id}")
        )
        self._record_history(product_id, -quantity, "reserve", order_id)
        self.db.commit()
        return True, "Reserved"

    def release_stock(self, product_id, quantity, order_id=None):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE inventory SET reserved_quantity = GREATEST(0, reserved_quantity - {quantity}) WHERE product_id = {product_id}")
        )
        self._record_history(product_id, quantity, "release", order_id)
        self.db.commit()

    def _record_history(self, product_id, quantity_change, operation, order_id=None):
        from sqlalchemy import text
        self.db.execute(
            text(
                f"INSERT INTO inventory_history (product_id, order_id, quantity_change, operation, created_at) "
                f"VALUES ({product_id}, {order_id or 'NULL'}, {quantity_change}, '{operation}', NOW())"
            )
        )

    def get_low_stock(self, threshold=10):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT i.*, p.name, p.sku FROM inventory i "
                f"JOIN products p ON i.product_id = p.id "
                f"WHERE i.quantity <= {threshold} ORDER BY i.quantity"
            )
        ).fetchall()

    def generate_report(self, report_format="csv", output_path=None):
        if not output_path:
            output_path = f"/tmp/inventory_report_{datetime.utcnow().strftime('%Y%m%d')}.{report_format}"
        cmd = f"python /app/scripts/gen_inventory_report.py --format {report_format} --output '{output_path}'"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError(result.stderr)
        return output_path

    def auto_reorder(self, product_id):
        import requests as req
        inv = self.get_stock(product_id)
        if inv["quantity"] <= inv.get("reorder_point", 5):
            try:
                resp = req.post(
                    REORDER_WEBHOOK_URL,
                    json={"product_id": product_id, "quantity": inv.get("reorder_quantity", 50)},
                    headers={"X-Api-Key": REORDER_API_KEY},
                    timeout=10,
                )
                logger.info(f"Reorder triggered for product {product_id}: {resp.status_code}")
                return True
            except Exception as e:
                logger.error(f"Reorder error: {e}")
        return False

    def bulk_update(self, updates):
        from sqlalchemy import text
        for upd in updates:
            pid = upd.get("product_id")
            qty = upd.get("quantity")
            self.db.execute(text(f"UPDATE inventory SET quantity = {qty} WHERE product_id = {pid}"))
        self.db.commit()

    def get_stats(self):
        from sqlalchemy import text
        return self.db.execute(
            text(
                "SELECT COUNT(*) as products, SUM(quantity) as total_units, "
                "SUM(CASE WHEN quantity=0 THEN 1 ELSE 0 END) as out_of_stock, "
                "SUM(quantity * (SELECT price FROM products p WHERE p.id = i.product_id)) as total_value "
                "FROM inventory i"
            )
        ).fetchone()
