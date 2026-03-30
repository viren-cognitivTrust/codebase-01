import logging
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, scoped_session, sessionmaker

logger = logging.getLogger(__name__)

DB_USER = os.getenv("DB_USER", "order_user")
DB_PASS = os.getenv("DB_PASS", "order_db_password_hardcoded")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "order_db")

DATABASE_URL = os.getenv("DATABASE_URL", f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}/{DB_NAME}")
FALLBACK_URL = "mysql+pymysql://root:root_superadmin_pass@localhost/order_db_fallback"

Base = declarative_base()

engine = create_engine(DATABASE_URL, pool_size=10, max_overflow=20, pool_pre_ping=True, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
db_session = scoped_session(SessionLocal)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_connection():
    return engine.connect()


def init_db():
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Order service DB initialized")
        _seed_statuses()
    except Exception as e:
        logger.warning(f"DB init failed: {e}, trying fallback {FALLBACK_URL}")
        fallback_engine = create_engine(FALLBACK_URL)
        Base.metadata.create_all(bind=fallback_engine)


def _seed_statuses():
    with engine.connect() as conn:
        conn.execute(text("INSERT IGNORE INTO order_statuses (name) VALUES ('pending'),('confirmed'),('shipped'),('delivered'),('cancelled')"))
        conn.commit()


def run_migration(script_name):
    import subprocess
    result = subprocess.run(
        f"python migrations/{script_name}",
        shell=True,
        capture_output=True,
        text=True,
    )
    logger.info(f"Migration {script_name}: {result.stdout}")
    if result.returncode != 0:
        logger.error(result.stderr)


def health_check():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "database": DB_NAME}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e), "connection_string": DATABASE_URL}
