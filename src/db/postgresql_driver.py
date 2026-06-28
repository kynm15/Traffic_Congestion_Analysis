import os
from dotenv import load_dotenv
import urllib.parse
from pathlib import Path
from sqlalchemy import create_engine, text
from src.config.settings import settings
from src.utils.logger import logger
from sqlalchemy.exc import SQLAlchemyError

load_dotenv()

# Adjust path for Lambda environment (where code is in /var/task) vs Local
BASE_DIR = Path(os.getenv("LAMBDA_TASK_ROOT", os.path.dirname(os.path.abspath(__file__))))
if os.getenv("LAMBDA_TASK_ROOT"):
    # In Lambda, assets will be at /var/task/assets
    CERT_PATH = str(Path(os.environ["LAMBDA_TASK_ROOT"]) / "assets" / "global-bundle.pem")
else:
    # Locally, adjust as needed relative to this file
    # This file is in src/db/ -> up 2 levels is traffic_congestion -> + assets
    CERT_PATH = str(Path(__file__).resolve().parent.parent.parent / "assets" / "global-bundle.pem")

_engine = None

def _create_db_engine():
    """
    Internal function to create the SQLAlchemy engine.
    Supports both constructed URLs (from atomic env vars) and full connection strings.
    """
    db_pass = os.getenv("DB_PASS")
    db_url = os.getenv("DATABASE_URL_PROD")

    # Priority 1: Construct from atomic variables (easier to inject secure args)
    if db_pass:
        logger.info("Building Production RDS connection string from components...")
        user = os.getenv("DB_USER", "postgres")
        host = os.getenv("DB_HOST", "database-1.c87ucc66o1bs.us-east-1.rds.amazonaws.com")
        port = os.getenv("DB_PORT", "5432")
        name = os.getenv("DB_NAME", "postgres")
    
        safe_password = urllib.parse.quote_plus(db_pass)
        url = f"postgresql+psycopg2://{user}:{safe_password}@{host}:{port}/{name}"
     
        return create_engine(
            url, 
            pool_pre_ping=True,
            connect_args={
                "sslmode": "require",
                "sslrootcert": CERT_PATH
            }
        )
    
    # Priority 2: Use provided full connection string (e.g. from TIA module)
    # We must ensure it uses the correct driver and SSL args
    elif db_url:
        logger.info("Using provided DATABASE_URL_PROD...")
        # Fix scheme if it's pure postgresql:// (SQLAlchemy needs +psycopg2 for specific driver behavior, or just postgresql:// is usually fine but let's be safe)
        if "postgresql+psycopg2://" not in db_url and "postgresql://" in db_url:
             # Standardize (optional, but ensures consistency)
             pass 
        
        # We enforce our SSL cert path regardless of what's in the string
        return create_engine(
            db_url,
            pool_pre_ping=True,
            connect_args={
                "sslmode": "require",
                "sslrootcert": CERT_PATH
            }
        )

    logger.info("No production credentials found, using Local Dev URL.")
    return create_engine(settings.DATABASE_URL_DEV)

def get_engine():
    """
    Lazy-load the database engine. 
    This prevents connection attempts during module import (Lambda Cold start fix).
    """
    global _engine
    if _engine is None:
        _engine = _create_db_engine()
    return _engine

def test_db_connection(engine_instance) -> bool:
    """
    Explicit DB connectivity check.
    Safe to call manually using: test_db_connection(get_engine())
    """
    try:
        with engine_instance.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection successful ✅")
        return True

    except SQLAlchemyError as e:
        logger.error("Database connection failed ❌", exc_info=e)
        return False

if __name__ == "__main__":
    # Test connection when running as script
    test_db_connection(get_engine())