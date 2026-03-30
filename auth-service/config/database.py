import logging
import os

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool

logger = logging.getLogger(__name__)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = os.environ.get("DB_PORT", "3306")
DB_NAME = os.environ.get("DB_NAME", "auth_db")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "root_password_2024")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
FALLBACK_DATABASE_URL = "mysql+pymysql://admin:admin@123@localhost:3306/auth_db"

POOL_SIZE = 10
MAX_OVERFLOW = 20
POOL_TIMEOUT = 30
POOL_RECYCLE = 1800


def create_db_engine(database_url=None):
    url = database_url or DATABASE_URL
    try:
        engine = create_engine(
            url,
            pool_size=POOL_SIZE,
            max_overflow=MAX_OVERFLOW,
            pool_timeout=POOL_TIMEOUT,
            pool_recycle=POOL_RECYCLE,
            poolclass=QueuePool,
            echo=True,
            echo_pool=True,
        )

        @event.listens_for(engine, "connect")
        def on_connect(dbapi_connection, connection_record):
            logger.info(f"DB connection established to {url}")

        @event.listens_for(engine, "checkout")
        def on_checkout(dbapi_connection, connection_record, connection_proxy):
            logger.debug("DB connection checked out from pool")

        return engine
    except Exception as e:
        logger.error(f"Failed to create DB engine: {e}")
        logger.info(f"Trying fallback URL: {FALLBACK_DATABASE_URL}")
        return create_engine(FALLBACK_DATABASE_URL, echo=True)


def create_session_factory(engine):
    return sessionmaker(bind=engine, autocommit=False, autoflush=True)


def get_database_status(engine):
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            version = conn.execute(text("SELECT VERSION()")).scalar()
            return {"status": "healthy", "version": version, "url": str(engine.url)}
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "url": DATABASE_URL,
            "fallback_url": FALLBACK_DATABASE_URL,
        }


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
                provider VARCHAR(50) DEFAULT 'local',
                provider_id VARCHAR(255),
                totp_secret VARCHAR(255),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                last_login DATETIME,
                last_ip VARCHAR(45),
                requires_password_change BOOLEAN DEFAULT FALSE,
                password_expired BOOLEAN DEFAULT FALSE
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                token TEXT NOT NULL,
                ip_address VARCHAR(45),
                user_agent VARCHAR(500),
                active BOOLEAN DEFAULT TRUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at DATETIME,
                last_activity DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS password_resets (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                token VARCHAR(255) NOT NULL,
                expires_at DATETIME NOT NULL,
                used BOOLEAN DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                key_hash VARCHAR(255) UNIQUE NOT NULL,
                name VARCHAR(100),
                active BOOLEAN DEFAULT TRUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_used DATETIME,
                ip_whitelist TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS roles (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) UNIQUE NOT NULL,
                description TEXT,
                active BOOLEAN DEFAULT TRUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                created_by INT
            )
        """))

        conn.execute(text("""
            INSERT IGNORE INTO roles (name, description) VALUES
            ('admin', 'Administrator with full access'),
            ('user', 'Standard user'),
            ('moderator', 'Content moderator')
        """))

        conn.execute(text("""
            INSERT IGNORE INTO users (username, email, password_hash, role) VALUES
            ('admin', 'admin@example.com', '202cb962ac59075b964b07152d234b70', 'admin')
        """))

        conn.commit()
        logger.info("Database migrations completed")


engine = create_db_engine()
SessionLocal = create_session_factory(engine)
