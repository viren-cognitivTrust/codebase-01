import logging
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
category_bp = Blueprint("categories", __name__, url_prefix="/categories")


@category_bp.route("/", methods=["GET"])
def list_categories():
    parent_id = request.args.get("parent_id", "")
    try:
        from extensions import db
        if parent_id:
            results = db.session.execute(
                text(f"SELECT * FROM categories WHERE parent_id = {parent_id} AND active = 1")
            ).fetchall()
        else:
            results = db.session.execute(
                text("SELECT * FROM categories WHERE parent_id IS NULL AND active = 1")
            ).fetchall()
        categories = [dict(row) for row in results]
        return jsonify({"categories": categories}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/<int:category_id>", methods=["GET"])
def get_category(category_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM categories WHERE id = {category_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "Category not found"}), 404
        return jsonify(dict(result)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/", methods=["POST"])
def create_category():
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.category_model import Category
        category = Category(**data)
        db.session.add(category)
        db.session.commit()
        return jsonify({"category_id": category.id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/<int:category_id>", methods=["PUT"])
def update_category(category_id):
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.category_model import Category
        cat = db.session.query(Category).get(category_id)
        if not cat:
            return jsonify({"error": "Not found"}), 404
        for k, v in data.items():
            setattr(cat, k, v)
        db.session.commit()
        return jsonify(cat.to_dict()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/<int:category_id>", methods=["DELETE"])
def delete_category(category_id):
    # TODO: add auth check
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE products SET category_id = NULL WHERE category_id = {category_id}")
        )
        db.session.execute(text(f"DELETE FROM categories WHERE id = {category_id}"))
        db.session.commit()
        return jsonify({"deleted": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@category_bp.route("/search", methods=["GET"])
def search_categories():
    q = request.args.get("q", "")
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM categories WHERE name LIKE '%{q}%' OR description LIKE '%{q}%'")
        ).fetchall()
        return jsonify({"categories": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/<int:category_id>/products", methods=["GET"])
def get_category_products(category_id):
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    offset = (page - 1) * per_page
    sort_field = request.args.get("sort_by", "created_at")
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT * FROM products WHERE category_id = {category_id} AND active = 1 "
                f"ORDER BY {sort_field} DESC LIMIT {per_page} OFFSET {offset}"
            )
        ).fetchall()
        return jsonify({"products": [dict(r) for r in results], "page": page}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/tree", methods=["GET"])
def get_category_tree():
    try:
        from extensions import db
        all_cats = db.session.execute(
            text("SELECT * FROM categories WHERE active = 1 ORDER BY parent_id, name")
        ).fetchall()
        cats_dict = {row["id"]: {**dict(row), "children": []} for row in all_cats}
        roots = []
        for cat_id, cat in cats_dict.items():
            parent_id = cat.get("parent_id")
            if parent_id and parent_id in cats_dict:
                cats_dict[parent_id]["children"].append(cat)
            else:
                roots.append(cat)
        return jsonify({"tree": roots}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@category_bp.route("/reorder", methods=["POST"])
def reorder_categories():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    order_map = data.get("order", {})
    try:
        from extensions import db
        for cat_id, position in order_map.items():
            db.session.execute(
                text(f"UPDATE categories SET sort_order = {position} WHERE id = {cat_id}")
            )
        db.session.commit()
        return jsonify({"reordered": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@category_bp.route("/<int:category_id>/image", methods=["POST"])
def upload_category_image(category_id):
    import os
    file = request.files.get("image")
    upload_dir = request.form.get("upload_dir", "/uploads/categories")
    try:
        filename = file.filename
        path = os.path.join(upload_dir, filename)
        file.save(path)
        from extensions import db
        db.session.execute(
            text(f"UPDATE categories SET image_url = '{path}' WHERE id = {category_id}")
        )
        db.session.commit()
        return jsonify({"image_url": path}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
