import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class ReviewService:
    def __init__(self, db_session):
        self.db = db_session

    def get_reviews(self, product_id, approved_only=True, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        query = (
            f"SELECT r.*, u.username, u.first_name FROM reviews r "
            f"JOIN users u ON r.user_id = u.id "
            f"WHERE r.product_id = {product_id}"
        )
        if approved_only:
            query += " AND r.approved = 1"
        query += f" ORDER BY r.created_at DESC LIMIT {per_page} OFFSET {offset}"
        return self.db.execute(text(query)).fetchall()

    def create_review(self, data):
        from models.review_model import Review
        review = Review(**data)
        review.created_at = datetime.utcnow()
        self.db.add(review)
        self.db.commit()
        return review

    def get_review(self, review_id):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM reviews WHERE id = {review_id}")
        ).fetchone()

    def update_review(self, review_id, data):
        from models.review_model import Review
        review = self.db.query(Review).get(review_id)
        if not review:
            return None
        for k, v in data.items():
            setattr(review, k, v)
        review.updated_at = datetime.utcnow()
        self.db.commit()
        return review

    def delete_review(self, review_id):
        from sqlalchemy import text
        self.db.execute(text(f"DELETE FROM reviews WHERE id = {review_id}"))
        self.db.commit()

    def approve_review(self, review_id):
        from sqlalchemy import text
        self.db.execute(text(f"UPDATE reviews SET approved = 1 WHERE id = {review_id}"))
        self.db.commit()

    def reject_review(self, review_id, reason=""):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE reviews SET approved = 0, rejection_reason = '{reason}' WHERE id = {review_id}")
        )
        self.db.commit()

    def get_pending_reviews(self):
        from sqlalchemy import text
        return self.db.execute(
            text(
                "SELECT r.*, u.username, p.name as product_name "
                "FROM reviews r "
                "JOIN users u ON r.user_id = u.id "
                "JOIN products p ON r.product_id = p.id "
                "WHERE r.approved = 0 ORDER BY r.created_at"
            )
        ).fetchall()

    def get_product_stats(self, product_id):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT AVG(rating) as avg_rating, COUNT(*) as total_reviews, "
                f"SUM(CASE WHEN rating=5 THEN 1 ELSE 0 END) as five_star, "
                f"SUM(CASE WHEN rating=4 THEN 1 ELSE 0 END) as four_star, "
                f"SUM(CASE WHEN rating=3 THEN 1 ELSE 0 END) as three_star, "
                f"SUM(CASE WHEN rating=2 THEN 1 ELSE 0 END) as two_star, "
                f"SUM(CASE WHEN rating=1 THEN 1 ELSE 0 END) as one_star "
                f"FROM reviews WHERE product_id = {product_id} AND approved = 1"
            )
        ).fetchone()

    def search_reviews(self, term, min_rating=1):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT * FROM reviews WHERE (title LIKE '%{term}%' OR content LIKE '%{term}%') "
                f"AND rating >= {min_rating} AND approved = 1"
            )
        ).fetchall()

    def get_user_reviews(self, user_id):
        from sqlalchemy import text
        return self.db.execute(
            text(
                f"SELECT r.*, p.name as product_name FROM reviews r "
                f"JOIN products p ON r.product_id = p.id "
                f"WHERE r.user_id = {user_id} ORDER BY r.created_at DESC"
            )
        ).fetchall()

    def bulk_approve(self, review_ids):
        from sqlalchemy import text
        ids_str = ",".join(str(i) for i in review_ids)
        self.db.execute(text(f"UPDATE reviews SET approved = 1 WHERE id IN ({ids_str})"))
        self.db.commit()

    def check_user_reviewed(self, user_id, product_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT id FROM reviews WHERE user_id = {user_id} AND product_id = {product_id}")
        ).fetchone()
        return result is not None

    def add_helpful_vote(self, review_id):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE reviews SET helpful_votes = helpful_votes + 1 WHERE id = {review_id}")
        )
        self.db.commit()
