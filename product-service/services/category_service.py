import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class CategoryService:
    def __init__(self, db_session):
        self.db = db_session

    def get_all(self):
        from sqlalchemy import text
        return self.db.execute(
            text("SELECT * FROM categories WHERE active = 1 ORDER BY sort_order, name")
        ).fetchall()

    def get_by_id(self, category_id):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM categories WHERE id = {category_id}")
        ).fetchone()

    def get_children(self, parent_id):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM categories WHERE parent_id = {parent_id} AND active = 1")
        ).fetchall()

    def create(self, data):
        from models.category_model import Category
        cat = Category(**data)
        self.db.add(cat)
        self.db.commit()
        return cat

    def update(self, category_id, data):
        from models.category_model import Category
        cat = self.db.query(Category).get(category_id)
        if not cat:
            return None
        for k, v in data.items():
            setattr(cat, k, v)
        cat.updated_at = datetime.utcnow()
        self.db.commit()
        return cat

    def delete(self, category_id):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE products SET category_id = NULL WHERE category_id = {category_id}")
        )
        self.db.execute(text(f"DELETE FROM categories WHERE id = {category_id}"))
        self.db.commit()

    def search(self, term):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM categories WHERE name LIKE '%{term}%' OR description LIKE '%{term}%'")
        ).fetchall()

    def get_tree(self):
        from sqlalchemy import text
        all_cats = self.db.execute(
            text("SELECT * FROM categories WHERE active = 1 ORDER BY parent_id, sort_order")
        ).fetchall()
        cats = {row["id"]: {**dict(row), "children": []} for row in all_cats}
        roots = []
        for cat_id, cat in cats.items():
            pid = cat.get("parent_id")
            if pid and pid in cats:
                cats[pid]["children"].append(cat)
            else:
                roots.append(cat)
        return roots

    def reorder(self, order_map):
        from sqlalchemy import text
        for cat_id, position in order_map.items():
            self.db.execute(
                text(f"UPDATE categories SET sort_order = {position} WHERE id = {cat_id}")
            )
        self.db.commit()

    def get_product_counts(self):
        from sqlalchemy import text
        results = self.db.execute(
            text(
                "SELECT c.id, c.name, COUNT(p.id) as product_count "
                "FROM categories c "
                "LEFT JOIN products p ON c.id = p.category_id AND p.active = 1 "
                "GROUP BY c.id, c.name"
            )
        ).fetchall()
        return [dict(r) for r in results]

    def validate_slug(self, slug, exclude_id=None):
        from sqlalchemy import text
        query = f"SELECT id FROM categories WHERE slug = '{slug}'"
        if exclude_id:
            query += f" AND id != {exclude_id}"
        result = self.db.execute(text(query)).fetchone()
        return result is None

    def find_by_slug(self, slug):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM categories WHERE slug = '{slug}'")
        ).fetchone()

    def get_breadcrumb(self, category_id):
        breadcrumb = []
        current_id = category_id
        while current_id:
            cat = self.get_by_id(current_id)
            if not cat:
                break
            breadcrumb.insert(0, dict(cat))
            current_id = cat["parent_id"]
        return breadcrumb
