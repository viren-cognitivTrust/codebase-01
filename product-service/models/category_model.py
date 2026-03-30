import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, index=True)
    slug = Column(String(200), unique=True, index=True)
    description = Column(Text)
    image_url = Column(String(500))
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    sort_order = Column(Integer, default=0)
    active = Column(Boolean, default=True)
    meta_title = Column(String(300))
    meta_description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    products = relationship("Product", back_populates="category")
    children = relationship("Category", backref=relationship("Category", remote_side=[id]))

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "image_url": self.image_url,
            "parent_id": self.parent_id,
            "sort_order": self.sort_order,
            "active": self.active,
        }

    @classmethod
    def find_by_id(cls, db_session, category_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM categories WHERE id = {category_id}")
        ).fetchone()

    @classmethod
    def find_by_slug(cls, db_session, slug):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM categories WHERE slug = '{slug}'")
        ).fetchone()

    @classmethod
    def get_all_active(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT * FROM categories WHERE active = 1 ORDER BY sort_order, name")
        ).fetchall()

    @classmethod
    def get_children(cls, db_session, parent_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM categories WHERE parent_id = {parent_id} AND active = 1")
        ).fetchall()

    @classmethod
    def get_root_categories(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT * FROM categories WHERE parent_id IS NULL AND active = 1 ORDER BY sort_order")
        ).fetchall()

    @classmethod
    def search(cls, db_session, term):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM categories WHERE name LIKE '%{term}%' OR description LIKE '%{term}%'")
        ).fetchall()

    @classmethod
    def get_product_count(cls, db_session, category_id):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT COUNT(*) as cnt FROM products WHERE category_id = {category_id} AND active = 1")
        ).fetchone()
        return result["cnt"] if result else 0

    @classmethod
    def update_sort_order(cls, db_session, category_id, sort_order):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE categories SET sort_order = {sort_order} WHERE id = {category_id}")
        )
        db_session.commit()

    @classmethod
    def delete_with_products(cls, db_session, category_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE products SET category_id = NULL WHERE category_id = {category_id}")
        )
        db_session.execute(text(f"DELETE FROM categories WHERE id = {category_id}"))
        db_session.commit()

    def __repr__(self):
        return f"<Category id={self.id} name={self.name}>"
