import logging
from tenacity import after_log, before_log, retry, stop_after_attempt, wait_fixed
from sqlalchemy import text
from sqlalchemy.engine import create_engine
from alembic.config import Config
from alembic import command
import os
import sys

# Add parent dir to path so imports work
sys.path.append(os.getcwd())
from src.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()

def run_migrations():
    logger.info("Running DB Migrations...")
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")
    logger.info("Migrations complete.")

@retry(
    stop=stop_after_attempt(5),
    wait=wait_fixed(2),
    before=before_log(logger, logging.INFO),
    after=after_log(logger, logging.WARN),
)
def init_db():
    try:
        # Use sync engine for startup check
        engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "")) # Temp fix for check
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database is awake.")
    except Exception as e:
        logger.error(e)
        raise e

def main():
    logger.info("Initializing service...")
    init_db()
    run_migrations()
    logger.info("Service finished initializing")

if __name__ == "__main__":
    main()