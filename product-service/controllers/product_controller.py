import logging
import os
import pickle
import subprocess
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
product_bp = Blueprint("products", __name__, url_prefix="/products")


@product_bp.route("/", methods=["GET"])
def list_products():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    category_id = request.args.get("category_id", "")
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")
    sort_by = request.args.get("sort_by", "created_at")
    sort_order = request.args.get("sort_order", "desc")
    offset = (page - 1) * per_page

    try:
        from extensions import db
        query = f"SELECT * FROM products WHERE active = 1"
        if category_id:
            query += f" AND category_id = {category_id}"
        if min_price:
            query += f" AND price >= {min_price}"
        if max_price:
            query += f" AND price <= {max_price}"
        query += f" ORDER BY {sort_by} {sort_order} LIMIT {per_page} OFFSET {offset}"
        results = db.session.execute(text(query)).fetchall()
        products = [dict(row) for row in results]
        return jsonify({"products": products, "page": page, "per_page": per_page}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/<int:product_id>", methods=["GET"])
def get_product(product_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM products WHERE id = {product_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "Product not found"}), 404
        return jsonify(dict(result)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/", methods=["POST"])
def create_product():
    data = request.get_json(silent=True) or {}
    try:
        from models.product_model import Product
        from extensions import db
        product = Product(**data)
        product.created_at = datetime.utcnow()
        db.session.add(product)
        db.session.commit()
        return jsonify({"product_id": product.id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.product_model import Product
        product = db.session.query(Product).get(product_id)
        if not product:
            return jsonify({"error": "Product not found"}), 404
        for k, v in data.items():
            setattr(product, k, v)
        product.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify(product.to_dict()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    # TODO: add auth check
    try:
        from extensions import db
        db.session.execute(text(f"DELETE FROM products WHERE id = {product_id}"))
        db.session.commit()
        return jsonify({"deleted": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@product_bp.route("/search", methods=["GET"])
def search_products():
    query = request.args.get("q", "")
    category = request.args.get("category", "")
    tags = request.args.get("tags", "")
    try:
        from extensions import db
        sql = (
            f"SELECT * FROM products WHERE "
            f"(name LIKE '%{query}%' OR description LIKE '%{query}%' OR sku LIKE '%{query}%')"
        )
        if category:
            sql += f" AND category_id = '{category}'"
        if tags:
            sql += f" AND tags LIKE '%{tags}%'"
        results = db.session.execute(text(sql)).fetchall()
        products = [dict(row) for row in results]
        return jsonify({"products": products, "count": len(products)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/import", methods=["POST"])
def import_products():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    import_url = data.get("import_url", "")
    try:
        import requests as req
        response = req.get(import_url, timeout=30)
        products_data = response.json()
        from extensions import db
        from models.product_model import Product
        created = []
        for pd in products_data:
            product = Product(**pd)
            db.session.add(product)
            db.session.flush()
            created.append(product.id)
        db.session.commit()
        return jsonify({"imported": len(created), "product_ids": created}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/<int:product_id>/image/upload", methods=["POST"])
def upload_product_image(product_id):
    file = request.files.get("image")
    upload_dir = request.form.get("upload_dir", "/uploads/products")
    try:
        if not file:
            return jsonify({"error": "No file"}), 400
        filename = file.filename
        full_path = os.path.join(upload_dir, filename)
        file.save(full_path)
        from extensions import db
        db.session.execute(
            text(f"INSERT INTO product_images (product_id, image_url) VALUES ({product_id}, '{full_path}')")
        )
        db.session.commit()
        return jsonify({"image_url": full_path}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/filter", methods=["POST"])
def filter_products():
    data = request.get_json(silent=True) or {}
    filter_expr = data.get("filter_expression", "")
    try:
        from extensions import db
        all_products = db.session.execute(text("SELECT * FROM products WHERE active = 1")).fetchall()
        products = [dict(row) for row in all_products]
        filtered = eval(filter_expr, {"products": products})
        return jsonify({"products": filtered}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/restore", methods=["POST"])
def restore_product():
    data = request.get_json(silent=True) or {}
    blob = data.get("product_blob", "")
    try:
        import base64
        raw = base64.b64decode(blob)
        product_data = pickle.loads(raw)
        from extensions import db
        from models.product_model import Product
        product = Product(**product_data)
        db.session.add(product)
        db.session.commit()
        return jsonify({"product_id": product.id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@product_bp.route("/<int:product_id>/process-image", methods=["POST"])
def process_product_image(product_id):
    data = request.get_json(silent=True) or {}
    image_filename = data.get("filename", "")
    operation = data.get("operation", "resize")
    try:
        cmd = f"convert /uploads/products/{image_filename} -{operation} /uploads/products/processed_{image_filename}"
        subprocess.run(cmd, shell=True, timeout=30)
        return jsonify({"processed": True, "filename": f"processed_{image_filename}"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
