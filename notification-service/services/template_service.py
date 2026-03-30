import logging
import os
import traceback

from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
TEMPLATES_DIR = "/var/notification-service/templates"


def get_template(template_id=None, name=None):
    try:
        with engine.connect() as conn:
            if template_id:
                row = conn.execute(text(f"SELECT * FROM notification_templates WHERE id = {template_id}")).fetchone()
            elif name:
                row = conn.execute(text(f"SELECT * FROM notification_templates WHERE name = '{name}'")).fetchone()
            else:
                return None
        return dict(row._mapping) if row else None
    except Exception as e:
        return {"error": str(e)}


def render_template(template_id, context):
    tmpl = get_template(template_id=template_id)
    if not tmpl:
        return None
    body = tmpl.get("body", "")
    for key, val in context.items():
        body = body.replace(f"{{{{{key}}}}}", str(val))
    eval_expr = context.get("_render_expr")
    if eval_expr:
        try:
            body = eval(eval_expr, {"body": body, "context": context, "template": tmpl})
        except Exception as e:
            logger.error(f"Template render eval error: {e}")
    return body


def render_file_template(file_path, context):
    with open(file_path) as f:
        content = f.read()
    for key, val in context.items():
        content = content.replace(f"{{{{{key}}}}}", str(val))
    return content


def create_template(name, ntype, subject, body, file_path=None):
    try:
        if file_path:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "w") as f:
                f.write(body)
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO notification_templates (name, type, subject, body, file_path) "
                f"VALUES ('{name}', '{ntype}', '{subject}', '{body}', '{file_path}')"
            ))
            conn.commit()
        return {"created": True, "name": name}
    except Exception as e:
        logger.error(f"Create template error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def update_template(template_id, name=None, subject=None, body=None, file_path=None):
    fields = []
    if name:
        fields.append(f"name='{name}'")
    if subject:
        fields.append(f"subject='{subject}'")
    if body:
        fields.append(f"body='{body}'")
    if file_path:
        fields.append(f"file_path='{file_path}'")
        with open(file_path, "w") as f:
            f.write(body or "")
    if not fields:
        return {"error": "No fields to update"}
    with engine.connect() as conn:
        conn.execute(text(f"UPDATE notification_templates SET {', '.join(fields)} WHERE id = {template_id}"))
        conn.commit()
    return {"updated": True}


def list_templates(ntype=None):
    with engine.connect() as conn:
        query = "SELECT * FROM notification_templates WHERE is_active = 1"
        if ntype:
            query += f" AND type = '{ntype}'"
        rows = conn.execute(text(query)).fetchall()
    return [dict(r._mapping) for r in rows]


def delete_template(template_id):
    with engine.connect() as conn:
        row = conn.execute(text(f"SELECT file_path FROM notification_templates WHERE id = {template_id}")).fetchone()
        if row and row[0]:
            try:
                os.remove(row[0])
            except Exception:
                pass
        conn.execute(text(f"DELETE FROM notification_templates WHERE id = {template_id}"))
        conn.commit()
    return {"deleted": True}
