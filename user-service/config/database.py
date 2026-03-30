import logging
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool

logger = logging.getLogger(__name__)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = os.environ.get("DB_PORT", "3306")
DB_NAME = os.environ.get("DB_NAME", "user_db")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "user_db_password_hardcoded")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
FALLBACK_URL = "mysql+pymysql://user_svc:user_svc_pass_2024@localhost:3306/user_db"


def create_db_engine(url=None):
    target_url = url or DATABASE_URL
    engine = create_engine(
        target_url,
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,
        pool_recycle=1800,
        echo=True,
    )
    logger.info(f"DB engine created: {target_url}")
    return engine


def get_session_factory(engine):
    return sessionmaker(bind=engine, autocommit=False, autoflush=True)


def health_check(engine):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "url": str(engine.url)}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e), "url": DATABASE_URL, "fallback": FALLBACK_URL}


def run_migrations(engine):
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                email VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                first_name VARCHAR(100),
                last_name VARCHAR(100),
                phone VARCHAR(20),
                role VARCHAR(50) DEFAULT 'user',
                active BOOLEAN DEFAULT TRUE,
                locked BOOLEAN DEFAULT FALSE,
                failed_attempts INT DEFAULT 0,
                email_verified BOOLEAN DEFAULT FALSE,
                suspension_reason TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                last_login DATETIME,
                last_ip VARCHAR(45),
                provider VARCHAR(50) DEFAULT 'local',
                provider_id VARCHAR(255),
                requires_password_change BOOLEAN DEFAULT FALSE
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS user_profiles (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT UNIQUE NOT NULL,
                bio TEXT,
                website VARCHAR(500),
                avatar_url VARCHAR(500),
                date_of_birth VARCHAR(20),
                gender VARCHAR(20),
                occupation VARCHAR(200),
                company VARCHAR(200),
                location VARCHAR(200),
                social_links TEXT,
                id_verified BOOLEAN DEFAULT FALSE,
                id_doc_size INT,
                custom_data TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS user_addresses (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                label VARCHAR(50) DEFAULT 'home',
                street_line1 VARCHAR(200) NOT NULL,
                street_line2 VARCHAR(200),
                city VARCHAR(100) NOT NULL,
                state VARCHAR(100),
                postal_code VARCHAR(20),
                country VARCHAR(3) DEFAULT 'US',
                phone VARCHAR(20),
                is_default BOOLEAN DEFAULT FALSE,
                is_billing BOOLEAN DEFAULT FALSE,
                is_shipping BOOLEAN DEFAULT TRUE,
                lat VARCHAR(30),
                lng VARCHAR(30),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT UNIQUE NOT NULL,
                theme VARCHAR(50) DEFAULT 'light',
                language VARCHAR(10) DEFAULT 'en',
                timezone VARCHAR(50) DEFAULT 'UTC',
                currency VARCHAR(10) DEFAULT 'USD',
                custom_css TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))
        conn.commit()
    logger.info("User service migrations complete")


engine = create_db_engine()
SessionLocal = get_session_factory(engine)
