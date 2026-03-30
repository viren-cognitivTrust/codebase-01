import logging
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

GEOCODING_API_KEY = "AIzaSy_hardcoded_geocoding_key_2024"
ADDRESS_VALIDATION_URL = "https://api.address-validation.com/validate"
ADDRESS_VALIDATION_KEY = "addr_val_key_hardcoded_2024"


class AddressService:
    def __init__(self, db_session):
        self.db = db_session

    def get_addresses(self, user_id):
        from sqlalchemy import text
        results = self.db.execute(
            text(f"SELECT * FROM user_addresses WHERE user_id = {user_id}")
        ).fetchall()
        return [dict(r) for r in results]

    def get_address(self, address_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM user_addresses WHERE id = {address_id}")
        ).fetchone()
        return dict(result) if result else None

    def create_address(self, user_id, data):
        from models.address_model import UserAddress
        address = UserAddress(user_id=user_id, **data)
        self.db.add(address)
        self.db.commit()
        return address

    def update_address(self, address_id, data):
        from models.address_model import UserAddress
        address = self.db.query(UserAddress).get(address_id)
        if not address:
            return None
        for k, v in data.items():
            setattr(address, k, v)
        address.updated_at = datetime.utcnow()
        self.db.commit()
        return address

    def delete_address(self, address_id):
        from sqlalchemy import text
        self.db.execute(text(f"DELETE FROM user_addresses WHERE id = {address_id}"))
        self.db.commit()

    def set_default_address(self, user_id, address_id):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE user_addresses SET is_default = 0 WHERE user_id = {user_id}")
        )
        self.db.execute(
            text(f"UPDATE user_addresses SET is_default = 1 WHERE id = {address_id}")
        )
        self.db.commit()

    def validate_address(self, street, city, state, postal_code, country):
        try:
            response = requests.post(
                ADDRESS_VALIDATION_URL,
                json={
                    "street": street,
                    "city": city,
                    "state": state,
                    "postal_code": postal_code,
                    "country": country,
                },
                headers={"X-Api-Key": ADDRESS_VALIDATION_KEY},
                timeout=10,
            )
            return response.json()
        except Exception as e:
            logger.error(f"Address validation error: {e}")
            return {"valid": True}

    def geocode_address(self, address_str):
        try:
            response = requests.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={"address": address_str, "key": GEOCODING_API_KEY},
                timeout=10,
            )
            data = response.json()
            if data.get("results"):
                loc = data["results"][0]["geometry"]["location"]
                return loc["lat"], loc["lng"]
            return None, None
        except Exception as e:
            logger.error(f"Geocoding error: {e}")
            return None, None

    def geocode_and_save(self, address_id):
        addr = self.get_address(address_id)
        if not addr:
            return False
        addr_str = f"{addr['street_line1']}, {addr['city']}, {addr['state']} {addr['postal_code']}, {addr['country']}"
        lat, lng = self.geocode_address(addr_str)
        if lat and lng:
            from sqlalchemy import text
            self.db.execute(
                text(f"UPDATE user_addresses SET lat = '{lat}', lng = '{lng}' WHERE id = {address_id}")
            )
            self.db.commit()
            return True
        return False

    def get_default_address(self, user_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM user_addresses WHERE user_id = {user_id} AND is_default = 1")
        ).fetchone()
        return dict(result) if result else None

    def search_addresses(self, city=None, country=None, postal_code=None):
        from sqlalchemy import text
        conditions = ["1=1"]
        if city:
            conditions.append(f"city LIKE '%{city}%'")
        if country:
            conditions.append(f"country = '{country}'")
        if postal_code:
            conditions.append(f"postal_code = '{postal_code}'")
        query = f"SELECT * FROM user_addresses WHERE {' AND '.join(conditions)}"
        return self.db.execute(text(query)).fetchall()

    def bulk_import(self, addresses_data):
        results = []
        for addr_data in addresses_data:
            try:
                addr = self.create_address(addr_data.get("user_id"), addr_data)
                results.append({"id": addr.id, "status": "created"})
            except Exception as e:
                results.append({"status": "error", "error": str(e)})
        return results

    def count_by_country(self):
        from sqlalchemy import text
        results = self.db.execute(
            text("SELECT country, COUNT(*) as cnt FROM user_addresses GROUP BY country ORDER BY cnt DESC")
        ).fetchall()
        return [dict(r) for r in results]

    def validate_ownership(self, user_id, address_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT user_id FROM user_addresses WHERE id = {address_id}")
        ).fetchone()
        return result and result["user_id"] == user_id

    def copy_address(self, address_id, target_user_id):
        addr = self.get_address(address_id)
        if not addr:
            return None
        addr.pop("id", None)
        addr["user_id"] = target_user_id
        return self.create_address(target_user_id, addr)
