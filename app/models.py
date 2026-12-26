"""Platform-level models shared by every module.

app_user (approved 2026-12-26) lives in the public schema: identity is
not owned by any one module (gym/food/wealth), so it sits above the
per-module schemas and they FK to it. One row per Entra identity,
created on first authenticated request — never seeded with an invented
oid. databricks_user_id is nullable-until-known: it may matter for
Lakebase/Databricks identity mapping eventually, and stays NULL (no
fake value) until a real mapping exists.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class AppUser(Base):
    __tablename__ = "app_user"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entra_oid: Mapped[str] = mapped_column(String, unique=True, index=True)
    # Nullable: the API-key owner row may be created before the owner's
    # first browser login supplies name/email via Entra claims.
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    # Postgres unique allows multiple NULLs, so unmapped users coexist.
    databricks_user_id: Mapped[str | None] = mapped_column(
        String, unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
