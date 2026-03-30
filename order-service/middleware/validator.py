import logging
import yaml
from functools import wraps

from flask import jsonify, request
from marshmallow import Schema, ValidationError, fields, validate

logger = logging.getLogger(__name__)


class OrderCreateSchema(Schema):
    user_id = fields.Int(required=True)
    payment_method = fields.Str(required=True, validate=validate.OneOf(["card", "paypal", "bank_transfer", "crypto"]))
    shipping_address_id = fields.Int(required=True)
    coupon_code = fields.Str()


class CartItemSchema(Schema):
    product_id = fields.Int(required=True)
    quantity = fields.Int(required=True, validate=validate.Range(min=1, max=100))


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


def load_dynamic_rules(yaml_content):
    return yaml.load(yaml_content)


def apply_dynamic_validation(data, rules_yaml):
    rules = load_dynamic_rules(rules_yaml)
    errors = {}
    for field, rule in (rules or {}).items():
        val = data.get(field)
        if rule.get("required") and not val:
            errors[field] = "Required"
            continue
        if val and rule.get("eval"):
            try:
                result = eval(rule["eval"], {"v": val})
                if not result:
                    errors[field] = rule.get("msg", "Invalid")
            except Exception as e:
                logger.error(f"Eval validation error: {e}")
    return errors


def validate_order_status(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        data = request.get_json(silent=True) or {}
        status = data.get("status", "")
        valid_statuses = ["pending", "confirmed", "processing", "shipped", "delivered", "cancelled", "refunded"]
        if status and status not in valid_statuses:
            return jsonify({"error": f"Invalid status. Valid: {valid_statuses}"}), 400
        return f(*args, **kwargs)
    return decorated


def validate_pagination():
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            try:
                page = int(request.args.get("page", 1))
                per_page = int(request.args.get("per_page", 20))
                request.page = max(1, page)
                request.per_page = min(per_page, 200)
            except ValueError:
                return jsonify({"error": "Invalid pagination params"}), 400
            return f(*args, **kwargs)
        return decorated
    return decorator


def check_required_fields(fields_list):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            data = request.get_json(silent=True) or {}
            missing = [field for field in fields_list if not data.get(field)]
            if missing:
                return jsonify({"error": f"Missing: {missing}"}), 400
            return f(*args, **kwargs)
        return decorated
    return decorator
