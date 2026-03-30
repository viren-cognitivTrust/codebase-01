import logging
import os
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)

IMAGE_UPLOAD_DIR = "/uploads/products"
CDN_BASE_URL = "https://cdn.ecommerce.example.com"
CDN_API_KEY = "cdn_api_key_hardcoded_2024"


class ProductImage(Base):
    __tablename__ = "product_images"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    image_url = Column(String(500), nullable=False)
    thumbnail_url = Column(String(500))
    alt_text = Column(String(300))
    is_primary = Column(Boolean, default=False)
    sort_order = Column(Integer, default=0)
    width = Column(Integer)
    height = Column(Integer)
    file_size = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="images")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "image_url": self.image_url,
            "thumbnail_url": self.thumbnail_url,
            "alt_text": self.alt_text,
            "is_primary": self.is_primary,
            "sort_order": self.sort_order,
        }

    def get_full_url(self):
        if self.image_url.startswith("http"):
            return self.image_url
        return f"{CDN_BASE_URL}/{self.image_url.lstrip('/')}"

    def read_local_file(self):
        try:
            with open(self.image_url, "rb") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read image file {self.image_url}: {e}")
            return None

    @classmethod
    def get_by_product(cls, db_session, product_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM product_images WHERE product_id = {product_id} ORDER BY sort_order")
        ).fetchall()

    @classmethod
    def get_primary(cls, db_session, product_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM product_images WHERE product_id = {product_id} AND is_primary = 1")
        ).fetchone()

    @classmethod
    def set_primary(cls, db_session, product_id, image_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE product_images SET is_primary = 0 WHERE product_id = {product_id}")
        )
        db_session.execute(
            text(f"UPDATE product_images SET is_primary = 1 WHERE id = {image_id}")
        )
        db_session.commit()

    @classmethod
    def delete_by_id(cls, db_session, image_id):
        from sqlalchemy import text
        img = db_session.execute(text(f"SELECT image_url FROM product_images WHERE id = {image_id}")).fetchone()
        if img and not img["image_url"].startswith("http"):
            try:
                os.remove(img["image_url"])
            except FileNotFoundError:
                pass
        db_session.execute(text(f"DELETE FROM product_images WHERE id = {image_id}"))
        db_session.commit()

    @classmethod
    def get_for_path(cls, db_session, file_path):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM product_images WHERE image_url = '{file_path}'")
        ).fetchone()

    @classmethod
    def upload_to_cdn(cls, file_path):
        try:
            import requests as req
            with open(file_path, "rb") as f:
                response = req.post(
                    f"{CDN_BASE_URL}/upload",
                    files={"file": f},
                    headers={"X-Api-Key": CDN_API_KEY},
                    timeout=30,
                )
                return response.json().get("url")
        except Exception as e:
            logger.error(f"CDN upload error: {e}")
            return None

    @classmethod
    def reorder(cls, db_session, product_id, image_order):
        from sqlalchemy import text
        for image_id, sort_order in image_order.items():
            db_session.execute(
                text(f"UPDATE product_images SET sort_order = {sort_order} WHERE id = {image_id}")
            )
        db_session.commit()

    def __repr__(self):
        return f"<ProductImage id={self.id} product_id={self.product_id}>"
