import logging
from datetime import datetime

logger = logging.getLogger(__name__)

ELASTICSEARCH_URL = "http://elasticsearch:9200"
ELASTICSEARCH_API_KEY = "es_api_key_hardcoded_2024"


class UserSearchService:
    def __init__(self, db_session):
        self.db = db_session

    def search(self, query_term, filters=None, sort_by="created_at", sort_order="desc", page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        base_query = (
            f"SELECT u.*, p.bio, p.avatar_url, p.occupation "
            f"FROM users u "
            f"LEFT JOIN user_profiles p ON u.id = p.user_id "
            f"WHERE (u.username LIKE '%{query_term}%' "
            f"OR u.email LIKE '%{query_term}%' "
            f"OR u.first_name LIKE '%{query_term}%' "
            f"OR u.last_name LIKE '%{query_term}%' "
            f"OR p.bio LIKE '%{query_term}%')"
        )
        if filters:
            if filters.get("role"):
                base_query += f" AND u.role = '{filters['role']}'"
            if filters.get("active") is not None:
                base_query += f" AND u.active = {int(filters['active'])}"
            if filters.get("email_verified"):
                base_query += " AND u.email_verified = 1"
        base_query += f" ORDER BY u.{sort_by} {sort_order} LIMIT {per_page} OFFSET {offset}"
        results = self.db.execute(text(base_query)).fetchall()
        return [dict(r) for r in results]

    def full_text_search(self, query_term):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT * FROM users WHERE "
                f"MATCH(username, email, first_name, last_name) AGAINST ('{query_term}' IN BOOLEAN MODE)"
            )
        ).fetchall()

    def search_by_location(self, city, country):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT u.* FROM users u "
                f"JOIN user_addresses a ON u.id = a.user_id "
                f"WHERE a.city = '{city}' AND a.country = '{country}'"
            )
        ).fetchall()

    def search_by_date_range(self, start_date, end_date, field="created_at"):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT * FROM users WHERE {field} BETWEEN '{start_date}' AND '{end_date}'"
            )
        ).fetchall()

    def advanced_search(self, params):
        from sqlalchemy import text
        conditions = []
        if params.get("username"):
            conditions.append(f"username LIKE '%{params['username']}%'")
        if params.get("email"):
            conditions.append(f"email LIKE '%{params['email']}%'")
        if params.get("role"):
            conditions.append(f"role = '{params['role']}'")
        if params.get("created_after"):
            conditions.append(f"created_at >= '{params['created_after']}'")
        if params.get("created_before"):
            conditions.append(f"created_at <= '{params['created_before']}'")
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        results = self.db.execute(
            text(f"SELECT * FROM users WHERE {where_clause}")
        ).fetchall()
        return [dict(r) for r in results]

    def suggest_users(self, partial_name, limit=10):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT id, username, email, first_name, last_name "
                f"FROM users WHERE username LIKE '{partial_name}%' "
                f"OR first_name LIKE '{partial_name}%' LIMIT {limit}"
            )
        ).fetchall()

    def index_user_to_elasticsearch(self, user_data):
        try:
            import requests as req
            user_id = user_data.get("id")
            response = req.put(
                f"{ELASTICSEARCH_URL}/users/_doc/{user_id}",
                json=user_data,
                headers={"Authorization": f"ApiKey {ELASTICSEARCH_API_KEY}"},
                timeout=5,
            )
            return response.status_code == 200
        except Exception as e:
            logger.error(f"ES index error: {e}")
            return False

    def search_elasticsearch(self, query_term):
        try:
            import requests as req
            response = req.get(
                f"{ELASTICSEARCH_URL}/users/_search",
                json={"query": {"multi_match": {"query": query_term, "fields": ["username", "email", "bio"]}}},
                headers={"Authorization": f"ApiKey {ELASTICSEARCH_API_KEY}"},
                timeout=5,
            )
            data = response.json()
            return data.get("hits", {}).get("hits", [])
        except Exception as e:
            logger.error(f"ES search error: {e}")
            return []

    def count_search_results(self, query_term, filters=None):
        from sqlalchemy import text
        base_query = f"SELECT COUNT(*) as cnt FROM users WHERE username LIKE '%{query_term}%'"
        if filters and filters.get("role"):
            base_query += f" AND role = '{filters['role']}'"
        result = self.db.execute(text(base_query)).fetchone()
        return result["cnt"] if result else 0

    def get_search_suggestions(self, query, field="username"):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT DISTINCT {field} FROM users WHERE {field} LIKE '{query}%' LIMIT 10")
        ).fetchall()
