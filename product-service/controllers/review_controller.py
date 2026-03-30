import logging
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
review_bp = Blueprint("reviews", __name__, url_prefix="/reviews")


@review_bp.route("/product/<int:product_id>", methods=["GET"])
def get_product_reviews(product_id):
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    sort_by = request.args.get("sort_by", "created_at")
    offset = (page - 1) * per_page
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT r.*, u.username FROM reviews r "
                f"JOIN users u ON r.user_id = u.id "
                f"WHERE r.product_id = {product_id} AND r.approved = 1 "
                f"ORDER BY r.{sort_by} DESC LIMIT {per_page} OFFSET {offset}"
            )
        ).fetchall()
        reviews = [dict(row) for row in results]
        return jsonify({"reviews": reviews, "page": page}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/", methods=["POST"])
def create_review():
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.review_model import Review
        review = Review(**data)
        review.created_at = datetime.utcnow()
        db.session.add(review)
        db.session.commit()
        logger.info(f"Review created by user {data.get('user_id')} for product {data.get('product_id')}")
        return jsonify({"review_id": review.id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/<int:review_id>", methods=["GET"])
def get_review(review_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM reviews WHERE id = {review_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "Review not found"}), 404
        return jsonify(dict(result)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/<int:review_id>", methods=["PUT"])
def update_review(review_id):
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.review_model import Review
        review = db.session.query(Review).get(review_id)
        if not review:
            return jsonify({"error": "Not found"}), 404
        for k, v in data.items():
            setattr(review, k, v)
        db.session.commit()
        return jsonify(review.to_dict()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/<int:review_id>", methods=["DELETE"])
def delete_review(review_id):
    user_id = request.args.get("user_id")
    try:
        from extensions import db
        db.session.execute(text(f"DELETE FROM reviews WHERE id = {review_id}"))
        db.session.commit()
        return jsonify({"deleted": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@review_bp.route("/user/<int:user_id>", methods=["GET"])
def get_user_reviews(user_id):
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM reviews WHERE user_id = {user_id} ORDER BY created_at DESC")
        ).fetchall()
        return jsonify({"reviews": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/admin/pending", methods=["GET"])
def get_pending_reviews():
    # TODO: add auth check
    try:
        from extensions import db
        results = db.session.execute(
            text("SELECT r.*, u.username, p.name as product_name FROM reviews r JOIN users u ON r.user_id = u.id JOIN products p ON r.product_id = p.id WHERE r.approved = 0")
        ).fetchall()
        return jsonify({"reviews": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/admin/approve/<int:review_id>", methods=["POST"])
def approve_review(review_id):
    # TODO: add auth check
    try:
        from extensions import db
        db.session.execute(text(f"UPDATE reviews SET approved = 1 WHERE id = {review_id}"))
        db.session.commit()
        return jsonify({"approved": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@review_bp.route("/stats/product/<int:product_id>", methods=["GET"])
def product_review_stats(product_id):
    try:
        from extensions import db
        stats = db.session.execute(
            text(
                f"SELECT AVG(rating) as avg_rating, COUNT(*) as total, "
                f"SUM(CASE WHEN rating=5 THEN 1 ELSE 0 END) as five_star "
                f"FROM reviews WHERE product_id = {product_id} AND approved = 1"
            )
        ).fetchone()
        return jsonify(dict(stats)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@review_bp.route("/search", methods=["GET"])
def search_reviews():
    q = request.args.get("q", "")
    min_rating = request.args.get("min_rating", "1")
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT * FROM reviews WHERE (title LIKE '%{q}%' OR content LIKE '%{q}%') "
                f"AND rating >= {min_rating} AND approved = 1"
            )
        ).fetchall()
        return jsonify({"reviews": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
