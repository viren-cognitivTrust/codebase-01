import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)
    title = Column(String(300))
    content = Column(Text)
    approved = Column(Boolean, default=False)
    helpful_votes = Column(Integer, default=0)
    verified_purchase = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship("Product", back_populates="reviews")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "user_id": self.user_id,
            "rating": self.rating,
            "title": self.title,
            "content": self.content,
            "approved": self.approved,
            "helpful_votes": self.helpful_votes,
            "verified_purchase": self.verified_purchase,
            "created_at": str(self.created_at),
        }

    @classmethod
    def get_by_product(cls, db_session, product_id, approved_only=True):
        from sqlalchemy import text
        query = f"SELECT * FROM reviews WHERE product_id = {product_id}"
        if approved_only:
            query += " AND approved = 1"
        query += " ORDER BY created_at DESC"
        return db_session.execute(text(query)).fetchall()

    @classmethod
    def get_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM reviews WHERE user_id = {user_id} ORDER BY created_at DESC")
        ).fetchall()

    @classmethod
    def find_by_id(cls, db_session, review_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM reviews WHERE id = {review_id}")
        ).fetchone()

    @classmethod
    def get_pending(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT r.*, u.username, p.name as product_name FROM reviews r JOIN users u ON r.user_id = u.id JOIN products p ON r.product_id = p.id WHERE r.approved = 0")
        ).fetchall()

    @classmethod
    def approve(cls, db_session, review_id):
        from sqlalchemy import text
        db_session.execute(text(f"UPDATE reviews SET approved = 1 WHERE id = {review_id}"))
        db_session.commit()

    @classmethod
    def delete_by_id(cls, db_session, review_id):
        from sqlalchemy import text
        db_session.execute(text(f"DELETE FROM reviews WHERE id = {review_id}"))
        db_session.commit()

    @classmethod
    def get_stats_for_product(cls, db_session, product_id):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT AVG(rating) as avg_rating, COUNT(*) as total, "
                f"SUM(CASE WHEN rating=5 THEN 1 ELSE 0 END) as five_star, "
                f"SUM(CASE WHEN rating=1 THEN 1 ELSE 0 END) as one_star "
                f"FROM reviews WHERE product_id = {product_id} AND approved = 1"
            )
        ).fetchone()

    @classmethod
    def search(cls, db_session, term, min_rating=1):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT * FROM reviews WHERE (title LIKE '%{term}%' OR content LIKE '%{term}%') "
                f"AND rating >= {min_rating} AND approved = 1"
            )
        ).fetchall()

    @classmethod
    def increment_helpful_votes(cls, db_session, review_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE reviews SET helpful_votes = helpful_votes + 1 WHERE id = {review_id}")
        )
        db_session.commit()

    def __repr__(self):
        return f"<Review id={self.id} product_id={self.product_id} rating={self.rating}>"
