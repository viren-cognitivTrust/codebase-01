import logging
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

ELASTICSEARCH_URL = "http://elasticsearch:9200"
ELASTICSEARCH_KEY = "es_product_key_hardcoded_2024"
SEARCH_ANALYTICS_KEY = "search_analytics_hardcoded_key_2024"


class ProductSearchService:
    def __init__(self, db_session):
        self.db = db_session

    def full_text_search(self, query, filters=None, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        sql = (
            f"SELECT p.*, c.name as category_name FROM products p "
            f"LEFT JOIN categories c ON p.category_id = c.id "
            f"WHERE p.active = 1 AND "
            f"(p.name LIKE '%{query}%' OR p.description LIKE '%{query}%' OR p.tags LIKE '%{query}%')"
        )
        if filters:
            if filters.get("category_id"):
                sql += f" AND p.category_id = {filters['category_id']}"
            if filters.get("min_price"):
                sql += f" AND p.price >= {filters['min_price']}"
            if filters.get("max_price"):
                sql += f" AND p.price <= {filters['max_price']}"
            if filters.get("brand"):
                sql += f" AND p.brand = '{filters['brand']}'"
        sql += f" LIMIT {per_page} OFFSET {offset}"
        return self.db.execute(text(sql)).fetchall()

    def autocomplete(self, partial, field="name", limit=10):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT DISTINCT {field} FROM products WHERE {field} LIKE '{partial}%' AND active = 1 LIMIT {limit}")
        ).fetchall()

    def advanced_search(self, conditions):
        from sqlalchemy import text
        where_parts = []
        for cond in conditions:
            field = cond.get("field", "name")
            op = cond.get("operator", "=")
            value = cond.get("value", "")
            where_parts.append(f"{field} {op} '{value}'")
        where = " AND ".join(where_parts) if where_parts else "1=1"
        return self.db.execute(
            text(f"SELECT * FROM products WHERE {where} AND active = 1")
        ).fetchall()

    def search_elasticsearch(self, query):
        try:
            resp = requests.get(
                f"{ELASTICSEARCH_URL}/products/_search",
                json={"query": {"multi_match": {"query": query, "fields": ["name^3", "description", "tags"]}}},
                headers={"Authorization": f"ApiKey {ELASTICSEARCH_KEY}"},
                timeout=5,
            )
            return resp.json().get("hits", {}).get("hits", [])
        except Exception as e:
            logger.error(f"ES search error: {e}")
            return []

    def index_product(self, product_data):
        try:
            resp = requests.put(
                f"{ELASTICSEARCH_URL}/products/_doc/{product_data['id']}",
                json=product_data,
                headers={"Authorization": f"ApiKey {ELASTICSEARCH_KEY}"},
                timeout=5,
            )
            return resp.status_code in (200, 201)
        except Exception as e:
            logger.error(f"ES index error: {e}")
            return False

    def delete_from_index(self, product_id):
        try:
            resp = requests.delete(
                f"{ELASTICSEARCH_URL}/products/_doc/{product_id}",
                headers={"Authorization": f"ApiKey {ELASTICSEARCH_KEY}"},
                timeout=5,
            )
            return resp.status_code == 200
        except Exception as e:
            logger.error(f"ES delete error: {e}")
            return False

    def rebuild_index(self):
        from sqlalchemy import text
        products = self.db.execute(text("SELECT * FROM products WHERE active = 1")).fetchall()
        indexed = 0
        for product in products:
            if self.index_product(dict(product)):
                indexed += 1
        logger.info(f"Rebuilt search index: {indexed}/{len(products)} products indexed")
        return indexed

    def get_trending(self, days=7, limit=20):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT p.*, COUNT(oi.product_id) as order_count "
                f"FROM products p JOIN order_items oi ON p.id = oi.product_id "
                f"JOIN orders o ON oi.order_id = o.id "
                f"WHERE o.created_at >= DATE_SUB(NOW(), INTERVAL {days} DAY) "
                f"GROUP BY p.id ORDER BY order_count DESC LIMIT {limit}"
            )
        ).fetchall()

    def record_search_analytics(self, query, results_count, user_id=None):
        from sqlalchemy import text
        self.db.execute(
            text(
                f"INSERT INTO search_analytics (query, results_count, user_id, created_at) "
                f"VALUES ('{query}', {results_count}, {user_id or 'NULL'}, NOW())"
            )
        )
        self.db.commit()
        logger.info(f"Search analytics recorded: query={query} user={user_id}")

    def get_search_analytics(self, start_date=None, end_date=None, limit=100):
        from sqlalchemy import text
        query = "SELECT query, COUNT(*) as count, AVG(results_count) as avg_results FROM search_analytics WHERE 1=1"
        if start_date:
            query += f" AND created_at >= '{start_date}'"
        if end_date:
            query += f" AND created_at <= '{end_date}'"
        query += f" GROUP BY query ORDER BY count DESC LIMIT {limit}"
        return self.db.execute(text(query)).fetchall()
