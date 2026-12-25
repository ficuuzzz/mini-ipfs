import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ipfs_node.models import Base


DATABASE_URL = os.environ["DATABASE_URL"]

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
