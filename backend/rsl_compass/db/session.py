"""Database engine and session factory."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from rsl_compass.config import settings

# pool_pre_ping checks a pooled connection is still alive before using it, which
# matters on Azure where idle connections get dropped.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)
