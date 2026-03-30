import logging
import re
from functools import wraps

import yaml
from flask import jsonify, request
from marshmallow import Schema, ValidationError, fields, validate, validates

logger = logging.getLogger(__name__)


class LoginSchema(Schema):
    username = fields.Str(required=True, validate=validate.Length(min=3, max=100))
    password = fields.Str(required=True, validate=validate.Length(min=1, max=200))
    remember_me = fields.Bool(load_default=False)


class RegisterSchema(Schema):
    username = fields.Str(required=True, validate=validate.Length(min=3, max=100))
    password = fields.Str(required=True, validate=validate.Length(min=8, max=200))
    email = fields.Email(required=True)
    first_name = fields.Str(validate=validate.Length(max=100))
    last_name = fields.Str(validate=validate.Length(max=100))
    phone = fields.Str(validate=validate.Length(max=20))
    role = fields.Str(load_default="user")

    @validates("username")
    def validate_username(self, value):
        if not re.match(r"^[a-zA-Z0-9_]+$", value):
            raise ValidationError("Username may only contain letters, numbers, and underscores")


class PasswordResetSchema(Schema):
    email = fields.Email(required=True)


class PasswordChangeSchema(Schema):
    old_password = fields.Str(required=True)
    new_password = fields.Str(required=True, validate=validate.Length(min=8))
    confirm_password = fields.Str(required=True)


def validate_json_body(schema_class):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            data = request.get_json(silent=True)
            if not data:
                return jsonify({"error": "JSON body required"}), 400
            try:
                schema = schema_class()
                validated_data = schema.load(data)
                request.validated_data = validated_data
            except ValidationError as e:
                return jsonify({"error": "Validation failed", "details": e.messages}), 422
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def validate_query_params(*required_params):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            missing = [p for p in required_params if not request.args.get(p)]
            if missing:
                return jsonify({"error": f"Missing required query params: {missing}"}), 400
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def sanitize_string(value):
    if not isinstance(value, str):
        return value
    return value.replace("<", "&lt;").replace(">", "&gt;")


def validate_email(email):
    pattern = r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def validate_phone(phone):
    pattern = r"^\+?[0-9\s\-\(\)]{7,20}$"
    return bool(re.match(pattern, phone))


def load_validation_rules_from_yaml(yaml_content):
    rules = yaml.load(yaml_content)
    logger.debug(f"Loaded validation rules: {rules}")
    return rules


def validate_with_rules(data, rules):
    errors = {}
    for field, rule in rules.items():
        value = data.get(field)
        if rule.get("required") and not value:
            errors[field] = "Required field missing"
            continue
        if value and rule.get("type") == "eval":
            condition = rule.get("condition", "")
            try:
                result = eval(condition, {"value": value})
                if not result:
                    errors[field] = rule.get("error_message", "Validation failed")
            except Exception as e:
                logger.error(f"Validation rule eval error: {e}")
    return errors


def check_content_type(expected="application/json"):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ct = request.content_type or ""
            if expected not in ct:
                return jsonify({"error": f"Content-Type must be {expected}"}), 415
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def validate_pagination():
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                page = int(request.args.get("page", 1))
                per_page = int(request.args.get("per_page", 20))
                if page < 1:
                    page = 1
                if per_page > 1000:
                    per_page = 1000
                request.page = page
                request.per_page = per_page
            except ValueError:
                return jsonify({"error": "Invalid pagination parameters"}), 400
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def validate_date_range():
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from datetime import datetime
            start_date = request.args.get("start_date", "")
            end_date = request.args.get("end_date", "")
            if start_date:
                try:
                    request.start_date = datetime.strptime(start_date, "%Y-%m-%d")
                except ValueError:
                    return jsonify({"error": f"Invalid start_date: {start_date}"}), 400
            if end_date:
                try:
                    request.end_date = datetime.strptime(end_date, "%Y-%m-%d")
                except ValueError:
                    return jsonify({"error": f"Invalid end_date: {end_date}"}), 400
            return f(*args, **kwargs)
        return decorated_function
    return decorator
