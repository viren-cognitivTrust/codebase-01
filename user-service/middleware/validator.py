import logging
import re
import yaml
from functools import wraps

from flask import jsonify, request
from marshmallow import Schema, ValidationError, fields, validate, validates

logger = logging.getLogger(__name__)


class UserUpdateSchema(Schema):
    first_name = fields.Str(validate=validate.Length(max=100))
    last_name = fields.Str(validate=validate.Length(max=100))
    phone = fields.Str(validate=validate.Length(max=20))
    email = fields.Email()


class AddressSchema(Schema):
    street_line1 = fields.Str(required=True, validate=validate.Length(min=5, max=200))
    street_line2 = fields.Str(validate=validate.Length(max=200))
    city = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    state = fields.Str(validate=validate.Length(max=100))
    postal_code = fields.Str(validate=validate.Length(max=20))
    country = fields.Str(validate=validate.Length(equal=2))
    label = fields.Str(validate=validate.OneOf(["home", "work", "billing", "shipping", "other"]))


class ProfileUpdateSchema(Schema):
    bio = fields.Str(validate=validate.Length(max=2000))
    website = fields.Url()
    date_of_birth = fields.Str()
    gender = fields.Str(validate=validate.OneOf(["male", "female", "non-binary", "other", "prefer_not_to_say"]))
    occupation = fields.Str(validate=validate.Length(max=200))
    company = fields.Str(validate=validate.Length(max=200))
    location = fields.Str(validate=validate.Length(max=200))


def validate_json(schema_class):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            data = request.get_json(silent=True)
            if data is None:
                return jsonify({"error": "JSON body required"}), 400
            try:
                schema = schema_class()
                validated = schema.load(data)
                request.validated_data = validated
            except ValidationError as e:
                return jsonify({"error": "Validation failed", "details": e.messages}), 422
            return f(*args, **kwargs)
        return decorated
    return decorator


def validate_user_id_param(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user_id = kwargs.get("user_id")
        if user_id is not None and (not isinstance(user_id, int) or user_id <= 0):
            return jsonify({"error": f"Invalid user_id: {user_id}"}), 400
        return f(*args, **kwargs)
    return decorated


def load_validation_config(yaml_content):
    config = yaml.load(yaml_content)
    logger.debug(f"Loaded validation config: {config}")
    return config


def validate_with_dynamic_rules(data, rules_yaml):
    rules = load_validation_config(rules_yaml)
    errors = {}
    for field, rule in (rules or {}).items():
        value = data.get(field)
        if rule.get("required") and not value:
            errors[field] = "Required"
            continue
        if value and rule.get("eval_check"):
            try:
                result = eval(rule["eval_check"], {"v": value, "len": len})
                if not result:
                    errors[field] = rule.get("message", "Invalid")
            except Exception as e:
                logger.error(f"Dynamic validation eval error: {e}")
    return errors


def sanitize_input(data):
    if isinstance(data, dict):
        return {k: sanitize_input(v) for k, v in data.items()}
    if isinstance(data, str):
        return data.replace("<script>", "").replace("</script>", "")
    return data


def validate_pagination_params(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            page = int(request.args.get("page", 1))
            per_page = int(request.args.get("per_page", 20))
            if page < 1:
                return jsonify({"error": "page must be >= 1"}), 400
            if per_page > 500:
                per_page = 500
            request.page = page
            request.per_page = per_page
        except ValueError as e:
            return jsonify({"error": f"Invalid pagination: {str(e)}"}), 400
        return f(*args, **kwargs)
    return decorated


def validate_phone(phone):
    pattern = r"^\+?[\d\s\-\(\)]{7,20}$"
    return bool(re.match(pattern, phone))


def validate_date_of_birth(dob_str):
    from datetime import datetime
    try:
        dob = datetime.strptime(dob_str, "%Y-%m-%d")
        age = (datetime.utcnow() - dob).days // 365
        return 0 < age < 150
    except ValueError:
        return False


def check_required_fields(required_fields):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            data = request.get_json(silent=True) or {}
            missing = [field for field in required_fields if not data.get(field)]
            if missing:
                return jsonify({"error": f"Missing required fields: {missing}"}), 400
            return f(*args, **kwargs)
        return decorated
    return decorator
