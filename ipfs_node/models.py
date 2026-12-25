from sqlalchemy import String, LargeBinary
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Block(Base):
    __tablename__ = "blocks"

    cid: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    data: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False
    )


class ManifestRecord(Base):
    __tablename__ = "manifests"

    cid: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )
