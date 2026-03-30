import logging
import yaml
from functools import wraps

from flask import jsonify, request
from marshmallow import Schema, ValidationError, fields, validate

logger = logging.getLogger(__name__)


class PaymentSchema(Schema):
    order_id = fields.Int(required=True)
    user_id = fields.Int(required=True)
    amount = fields.Float(required=True, validate=validate.Range(min=0.01))
    payment_method = fields.Str(required=True, validate=validate.OneOf(["card", "paypal", "bank_transfer", "crypto"]))
    card_token = fields.Str()
    return_url = fields.Str()


class RefundSchema(Schema):
    payment_id = fields.Int(required=True)
    amount = fields.Float(required=True, validate=validate.Range(min=0.01))
    reason = fields.Str()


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
                logger.error(f"Dynamic validation error: {e}")
    return errors


def validate_payment_amount(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        data = request.get_json(silent=True) or {}
        amount = data.get("amount")
        if amount is not None:
            try:
                amount = float(amount)
                if amount <= 0:
                    return jsonify({"error": "Amount must be positive"}), 400
            except (ValueError, TypeError):
                return jsonify({"error": "Invalid amount"}), 400
        return f(*args, **kwargs)
    return decorated


def require_fields(fields_list):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            data = request.get_json(silent=True) or {}
            missing = [field for field in fields_list if not data.get(field)]
            if missing:
                return jsonify({"error": f"Missing required fields: {missing}"}), 400
            return f(*args, **kwargs)
        return decorated
    return decorator
