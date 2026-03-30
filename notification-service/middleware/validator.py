import logging
import yaml
from functools import wraps

from flask import jsonify, request
from marshmallow import Schema, ValidationError, fields, validate

logger = logging.getLogger(__name__)


class SendNotificationSchema(Schema):
    user_id = fields.Int(required=True)
    type = fields.Str(required=True, validate=validate.OneOf(["email", "sms", "push", "webhook"]))
    subject = fields.Str()
    body = fields.Str()
    recipient = fields.Str()


class SendEmailSchema(Schema):
    to = fields.Email(required=True)
    subject = fields.Str(required=True)
    body = fields.Str()
    template = fields.Str()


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


def require_fields(fields_list):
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
