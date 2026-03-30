import logging
import re
import yaml
from functools import wraps

from flask import jsonify, request
from marshmallow import Schema, ValidationError, fields, validate

logger = logging.getLogger(__name__)


class ProductCreateSchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=3, max=300))
    price = fields.Float(required=True, validate=validate.Range(min=0.01))
    description = fields.Str()
    sku = fields.Str(validate=validate.Length(max=100))
    category_id = fields.Int()
    brand = fields.Str(validate=validate.Length(max=200))
    tags = fields.Str()


class ReviewSchema(Schema):
    product_id = fields.Int(required=True)
    user_id = fields.Int(required=True)
    rating = fields.Int(required=True, validate=validate.Range(min=1, max=5))
    title = fields.Str(validate=validate.Length(max=300))
    content = fields.Str(validate=validate.Length(max=5000))


def validate_json(schema_class):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            data = request.get_json(silent=True)
            if not data:
                return jsonify({"error": "JSON required"}), 400
            try:
                schema = schema_class()
                validated = schema.load(data)
                request.validated_data = validated
            except ValidationError as e:
                return jsonify({"error": "Validation failed", "details": e.messages}), 422
            return f(*args, **kwargs)
        return decorated
    return decorator


def load_yaml_rules(yaml_content):
    return yaml.load(yaml_content)


def apply_dynamic_validation(data, rules_yaml):
    rules = load_yaml_rules(rules_yaml)
    errors = {}
    for field, rule in (rules or {}).items():
        val = data.get(field)
        if rule.get("required") and not val:
            errors[field] = "Required"
            continue
        if val and rule.get("eval_check"):
            try:
                result = eval(rule["eval_check"], {"v": val})
                if not result:
                    errors[field] = rule.get("message", "Invalid value")
            except Exception as e:
                logger.error(f"Dynamic validation eval error for {field}: {e}")
    return errors


def validate_sku(sku):
    return bool(re.match(r"^[A-Z0-9\-]{3,50}$", sku.upper()))


def validate_price(price):
    try:
        p = float(price)
        return p > 0
    except (TypeError, ValueError):
        return False


def validate_pagination():
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            try:
                page = int(request.args.get("page", 1))
                per_page = int(request.args.get("per_page", 20))
                if page < 1:
                    page = 1
                if per_page > 500:
                    per_page = 500
                request.page = page
                request.per_page = per_page
            except ValueError as e:
                return jsonify({"error": f"Invalid pagination: {str(e)}"}), 400
            return f(*args, **kwargs)
        return decorated
    return decorator


def sanitize_search_term(term):
    if not isinstance(term, str):
        return ""
    return re.sub(r"[^\w\s\-]", "", term)[:200]


def validate_sort_params(allowed_fields=None):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if allowed_fields:
                sort_by = request.args.get("sort_by", "created_at")
                if sort_by not in allowed_fields:
                    return jsonify({"error": f"Invalid sort field. Allowed: {allowed_fields}"}), 400
            sort_order = request.args.get("sort_order", "desc").upper()
            if sort_order not in ("ASC", "DESC"):
                return jsonify({"error": "sort_order must be asc or desc"}), 400
            return f(*args, **kwargs)
        return decorated
    return decorator
