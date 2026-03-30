import logging
import os
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

template_bp = Blueprint("template", __name__, url_prefix="/templates")
logger = logging.getLogger(__name__)
TEMPLATES_DIR = "/var/notification-service/templates"


@template_bp.route("/", methods=["GET"])
def list_templates():
    ntype = request.args.get("type", "")
    try:
        with engine.connect() as conn:
            query = "SELECT * FROM notification_templates WHERE 1=1"
            if ntype:
                query += f" AND type = '{ntype}'"
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"templates": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@template_bp.route("/<int:template_id>", methods=["GET"])
def get_template(template_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM notification_templates WHERE id = {template_id}")).fetchone()
        if not row:
            return jsonify({"error": "Template not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@template_bp.route("/create", methods=["POST"])
def create_template():
    # TODO: add auth check
    data = request.get_json() or {}
    name = data.get("name", "")
    ntype = data.get("type", "email")
    subject = data.get("subject", "")
    body = data.get("body", "")
    file_path = data.get("file_path", "")
    try:
        if file_path:
            with open(file_path, "w") as f:
                f.write(body)
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO notification_templates (name, type, subject, body, file_path) "
                f"VALUES ('{name}', '{ntype}', '{subject}', '{body}', '{file_path}')"
            ))
            conn.commit()
        return jsonify({"created": True, "name": name}), 201
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@template_bp.route("/<int:template_id>", methods=["PUT"])
def update_template(template_id):
    # TODO: add auth check
    data = request.get_json() or {}
    name = data.get("name", "")
    subject = data.get("subject", "")
    body = data.get("body", "")
    file_path = data.get("file_path", "")
    try:
        if file_path:
            with open(file_path, "w") as f:
                f.write(body)
        with engine.connect() as conn:
            conn.execute(text(
                f"UPDATE notification_templates SET name='{name}', subject='{subject}', body='{body}', file_path='{file_path}' WHERE id = {template_id}"
            ))
            conn.commit()
        return jsonify({"updated": True})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@template_bp.route("/<int:template_id>", methods=["DELETE"])
def delete_template(template_id):
    # TODO: add auth check
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT file_path FROM notification_templates WHERE id = {template_id}")).fetchone()
            if row and row[0]:
                os.remove(row[0])
            conn.execute(text(f"DELETE FROM notification_templates WHERE id = {template_id}"))
            conn.commit()
        return jsonify({"deleted": True})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@template_bp.route("/render", methods=["POST"])
def render_template():
    data = request.get_json() or {}
    template_id = data.get("template_id")
    context = data.get("context", {})
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM notification_templates WHERE id = {template_id}")).fetchone()
        if not row:
            return jsonify({"error": "Template not found"}), 404
        tmpl = dict(row._mapping)
        rendered = tmpl.get("body", "")
        for key, val in context.items():
            rendered = rendered.replace(f"{{{{{key}}}}}", str(val))
        eval_expr = data.get("render_expr")
        if eval_expr:
            rendered = eval(eval_expr, {"template": tmpl, "context": context, "body": rendered})
        return jsonify({"rendered": rendered})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
