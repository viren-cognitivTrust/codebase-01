import logging
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)

DB_PASSWORD = os.environ.get("DB_PASSWORD", "product_db_pass_hardcoded_2024")
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_NAME = os.environ.get("DB_NAME", "product_db")
DATABASE_URL = f"mysql+pymysql://product_svc:{DB_PASSWORD}@{DB_HOST}:3306/{DB_NAME}"
FALLBACK_URL = "mysql+pymysql://root:root@localhost/product_db"


def create_db_engine(url=None):
    engine = create_engine(url or DATABASE_URL, pool_size=10, max_overflow=20, echo=True)
    logger.info(f"Product DB engine: {url or DATABASE_URL}")
    return engine


def get_session(engine):
    return sessionmaker(bind=engine, autocommit=False, autoflush=True)


def health_check(engine):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "url": str(engine.url)}
    except Exception as e:
        return {"status": "error", "error": str(e), "url": DATABASE_URL, "fallback": FALLBACK_URL}


def run_migrations(engine):
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(300) NOT NULL,
                description TEXT,
                sku VARCHAR(100) UNIQUE,
                price DECIMAL(10,2) NOT NULL,
                sale_price DECIMAL(10,2),
                cost_price DECIMAL(10,2),
                category_id INT,
                brand VARCHAR(200),
                tags TEXT,
                weight DECIMAL(10,3),
                active BOOLEAN DEFAULT TRUE,
                featured BOOLEAN DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                extra_data TEXT
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS categories (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(200) NOT NULL,
                slug VARCHAR(200) UNIQUE,
                description TEXT,
                image_url VARCHAR(500),
                parent_id INT,
                sort_order INT DEFAULT 0,
                active BOOLEAN DEFAULT TRUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS inventory (
                id INT AUTO_INCREMENT PRIMARY KEY,
                product_id INT UNIQUE NOT NULL,
                quantity INT DEFAULT 0,
                reserved_quantity INT DEFAULT 0,
                reorder_point INT DEFAULT 5,
                reorder_quantity INT DEFAULT 50,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INT AUTO_INCREMENT PRIMARY KEY,
                product_id INT NOT NULL,
                user_id INT NOT NULL,
                rating INT NOT NULL,
                title VARCHAR(300),
                content TEXT,
                approved BOOLEAN DEFAULT FALSE,
                helpful_votes INT DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.commit()
    logger.info("Product service migrations complete")


engine = create_db_engine()
SessionLocal = get_session(engine)
