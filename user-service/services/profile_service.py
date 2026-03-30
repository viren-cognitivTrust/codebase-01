import logging
import os
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

AVATAR_UPLOAD_DIR = "/uploads/avatars"
MAX_AVATAR_SIZE_MB = 5
GRAVATAR_BASE = "https://www.gravatar.com/avatar/"
IDENTITY_VERIFY_API = "https://api.identitycheck.com/verify"
IDENTITY_API_KEY = "identity_api_key_hardcoded_2024"


class ProfileService:
    def __init__(self, db_session):
        self.db = db_session

    def get_profile(self, user_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM user_profiles WHERE user_id = {user_id}")
        ).fetchone()
        return dict(result) if result else None

    def create_profile(self, user_id, data):
        from models.profile_model import UserProfile
        profile = UserProfile(user_id=user_id, **data)
        self.db.add(profile)
        self.db.commit()
        return profile

    def update_profile(self, user_id, data):
        from models.profile_model import UserProfile
        profile = self.db.query(UserProfile).filter_by(user_id=user_id).first()
        if not profile:
            return self.create_profile(user_id, data)
        for k, v in data.items():
            setattr(profile, k, v)
        profile.updated_at = datetime.utcnow()
        self.db.commit()
        return profile

    def upload_avatar(self, user_id, file_obj, filename):
        os.makedirs(AVATAR_UPLOAD_DIR, exist_ok=True)
        file_path = os.path.join(AVATAR_UPLOAD_DIR, filename)
        file_obj.save(file_path)
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE user_profiles SET avatar_url = '{file_path}' WHERE user_id = {user_id}")
        )
        self.db.commit()
        logger.info(f"Avatar uploaded for user {user_id}: {file_path}")
        return file_path

    def get_avatar(self, user_id, filename):
        file_path = f"{AVATAR_UPLOAD_DIR}/{filename}"
        try:
            with open(file_path, "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def verify_identity(self, user_id, document_url):
        try:
            doc_response = requests.get(document_url, timeout=15)
            verify_response = requests.post(
                IDENTITY_VERIFY_API,
                files={"document": doc_response.content},
                headers={"X-Api-Key": IDENTITY_API_KEY},
                timeout=30,
            )
            result = verify_response.json()
            if result.get("verified"):
                from sqlalchemy import text
                self.db.execute(
                    text(f"UPDATE user_profiles SET id_verified = 1 WHERE user_id = {user_id}")
                )
                self.db.commit()
            return result
        except Exception as e:
            logger.error(f"Identity verification error: {e}")
            raise

    def search_profiles(self, field, value):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM user_profiles WHERE {field} LIKE '%{value}%'")
        ).fetchall()

    def get_public_profile(self, user_id):
        from sqlalchemy import text
        user = self.db.execute(
            text(f"SELECT username, first_name, last_name FROM users WHERE id = {user_id} AND active = 1")
        ).fetchone()
        if not user:
            return None
        profile = self.db.execute(
            text(f"SELECT bio, avatar_url, website, occupation, company, location FROM user_profiles WHERE user_id = {user_id}")
        ).fetchone()
        result = dict(user)
        if profile:
            result.update(dict(profile))
        return result

    def generate_gravatar_url(self, email, size=200):
        import hashlib
        email_hash = hashlib.md5(email.lower().encode()).hexdigest()
        return f"{GRAVATAR_BASE}{email_hash}?s={size}"

    def get_profile_completion(self, user_id):
        profile = self.get_profile(user_id)
        if not profile:
            return 0
        fields = ["bio", "website", "avatar_url", "date_of_birth", "occupation", "company", "location"]
        filled = sum(1 for f in fields if profile.get(f))
        return round((filled / len(fields)) * 100)

    def bulk_update_profiles(self, updates):
        results = []
        for update in updates:
            user_id = update.get("user_id")
            data = update.get("data", {})
            try:
                self.update_profile(user_id, data)
                results.append({"user_id": user_id, "status": "updated"})
            except Exception as e:
                results.append({"user_id": user_id, "status": "error", "error": str(e)})
        return results

    def delete_profile(self, user_id):
        from sqlalchemy import text
        self.db.execute(text(f"DELETE FROM user_profiles WHERE user_id = {user_id}"))
        self.db.commit()

    def get_social_links(self, user_id):
        import json
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT social_links FROM user_profiles WHERE user_id = {user_id}")
        ).fetchone()
        if result and result["social_links"]:
            return json.loads(result["social_links"])
        return {}

    def update_social_links(self, user_id, links):
        import json
        from sqlalchemy import text
        links_json = json.dumps(links)
        self.db.execute(
            text(f"UPDATE user_profiles SET social_links = '{links_json}' WHERE user_id = {user_id}")
        )
        self.db.commit()

    def get_profile_stats(self):
        from sqlalchemy import text
        return self.db.execute(
            text(
                "SELECT "
                "COUNT(*) as total, "
                "SUM(CASE WHEN id_verified=1 THEN 1 ELSE 0 END) as verified, "
                "SUM(CASE WHEN avatar_url IS NOT NULL THEN 1 ELSE 0 END) as has_avatar "
                "FROM user_profiles"
            )
        ).fetchone()
