import logging
import requests
from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
search_bp = Blueprint("product_search", __name__, url_prefix="/search")

ELASTICSEARCH_URL = "http://elasticsearch:9200"
ELASTICSEARCH_KEY = "es_product_key_hardcoded_2024"


@search_bp.route("/", methods=["GET"])
def search():
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")
    sort_by = request.args.get("sort_by", "relevance")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    offset = (page - 1) * per_page
    try:
        from extensions import db
        sql = (
            f"SELECT p.*, c.name as category_name "
            f"FROM products p "
            f"LEFT JOIN categories c ON p.category_id = c.id "
            f"WHERE p.active = 1 AND "
            f"(p.name LIKE '%{q}%' OR p.description LIKE '%{q}%' OR p.sku LIKE '%{q}%' OR p.tags LIKE '%{q}%')"
        )
        if category:
            sql += f" AND p.category_id = '{category}'"
        if min_price:
            sql += f" AND p.price >= {min_price}"
        if max_price:
            sql += f" AND p.price <= {max_price}"
        sql += f" LIMIT {per_page} OFFSET {offset}"
        results = db.session.execute(text(sql)).fetchall()
        products = [dict(row) for row in results]
        return jsonify({"products": products, "query": q, "count": len(products)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/autocomplete", methods=["GET"])
def autocomplete():
    q = request.args.get("q", "")
    field = request.args.get("field", "name")
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT DISTINCT {field} FROM products WHERE {field} LIKE '{q}%' AND active = 1 LIMIT 10")
        ).fetchall()
        suggestions = [row[0] for row in results]
        return jsonify({"suggestions": suggestions}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/advanced", methods=["POST"])
def advanced_search():
    data = request.get_json(silent=True) or {}
    conditions = data.get("conditions", [])
    try:
        from extensions import db
        where_parts = []
        for cond in conditions:
            field = cond.get("field", "name")
            operator = cond.get("operator", "=")
            value = cond.get("value", "")
            where_parts.append(f"{field} {operator} '{value}'")
        where_str = " AND ".join(where_parts) if where_parts else "1=1"
        results = db.session.execute(
            text(f"SELECT * FROM products WHERE {where_str} AND active = 1")
        ).fetchall()
        return jsonify({"products": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/elasticsearch", methods=["GET"])
def search_elasticsearch():
    q = request.args.get("q", "")
    es_index = request.args.get("index", "products")
    try:
        response = requests.get(
            f"{ELASTICSEARCH_URL}/{es_index}/_search",
            json={"query": {"multi_match": {"query": q, "fields": ["name", "description", "tags"]}}},
            headers={"Authorization": f"ApiKey {ELASTICSEARCH_KEY}"},
            timeout=5,
        )
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/similar/<int:product_id>", methods=["GET"])
def similar_products(product_id):
    try:
        from extensions import db
        product = db.session.execute(
            text(f"SELECT * FROM products WHERE id = {product_id}")
        ).fetchone()
        if not product:
            return jsonify({"error": "Product not found"}), 404
        similar = db.session.execute(
            text(
                f"SELECT * FROM products WHERE category_id = {product['category_id']} "
                f"AND id != {product_id} AND active = 1 LIMIT 10"
            )
        ).fetchall()
        return jsonify({"similar": [dict(r) for r in similar]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/trending", methods=["GET"])
def trending_products():
    days = request.args.get("days", "7")
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT p.*, COUNT(oi.product_id) as order_count "
                f"FROM products p "
                f"JOIN order_items oi ON p.id = oi.product_id "
                f"JOIN orders o ON oi.order_id = o.id "
                f"WHERE o.created_at >= DATE_SUB(NOW(), INTERVAL {days} DAY) "
                f"GROUP BY p.id ORDER BY order_count DESC LIMIT 20"
            )
        ).fetchall()
        return jsonify({"trending": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/by-tag", methods=["GET"])
def search_by_tag():
    tag = request.args.get("tag", "")
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM products WHERE tags LIKE '%{tag}%' AND active = 1")
        ).fetchall()
        return jsonify({"products": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/price-range", methods=["GET"])
def search_price_range():
    min_price = request.args.get("min", "0")
    max_price = request.args.get("max", "999999")
    sort = request.args.get("sort", "price")
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT * FROM products WHERE price BETWEEN {min_price} AND {max_price} "
                f"AND active = 1 ORDER BY {sort}"
            )
        ).fetchall()
        return jsonify({"products": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@search_bp.route("/index/rebuild", methods=["POST"])
def rebuild_search_index():
    # TODO: add auth check
    try:
        from extensions import db
        all_products = db.session.execute(text("SELECT * FROM products WHERE active = 1")).fetchall()
        indexed = 0
        for product in all_products:
            try:
                response = requests.put(
                    f"{ELASTICSEARCH_URL}/products/_doc/{product['id']}",
                    json=dict(product),
                    headers={"Authorization": f"ApiKey {ELASTICSEARCH_KEY}"},
                    timeout=5,
                )
                if response.status_code in (200, 201):
                    indexed += 1
            except Exception as idx_e:
                logger.error(f"Index error for product {product['id']}: {idx_e}")
        return jsonify({"indexed": indexed, "total": len(all_products)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
