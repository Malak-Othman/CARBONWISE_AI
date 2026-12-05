from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from backend.app.db.base import Base


class EngineeringEquationSource(Base):
    __tablename__ = "engineering_equation_sources"

    source_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    authors: Mapped[str] = mapped_column(Text, nullable=False)
    publication_year: Mapped[int] = mapped_column(nullable=False)
    publisher: Mapped[str] = mapped_column(String(300), nullable=False)
    doi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    license: Mapped[str | None] = mapped_column(String(200), nullable=True)
    retrieval_status: Mapped[str] = mapped_column(String(40), nullable=False)
    retrieved_and_inspected: Mapped[bool] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class EngineeringEquationRecord(Base):
    __tablename__ = "engineering_equation_records"

    equation_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    domain: Mapped[str] = mapped_column(String(120), nullable=False)
    subdomain: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    formula: Mapped[str] = mapped_column(Text, nullable=False)
    formula_notation: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False)
    required_inputs: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False)
    calculated_outputs: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False)
    engineering_purpose: Mapped[str] = mapped_column(Text, nullable=False)
    applicable_technology: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    workflow_stages: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    assumptions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    validity_range: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    implementation_path: Mapped[str] = mapped_column(String(500), nullable=False)
    implementation_function: Mapped[str] = mapped_column(String(200), nullable=False)
    validation_status: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    version: Mapped[str] = mapped_column(String(48), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class EngineeringEquationSourceLink(Base):
    __tablename__ = "engineering_equation_source_links"

    equation_id: Mapped[str] = mapped_column(
        String(96),
        ForeignKey("engineering_equation_records.equation_id", ondelete="CASCADE"),
        primary_key=True,
    )
    source_id: Mapped[str] = mapped_column(
        String(96),
        ForeignKey("engineering_equation_sources.source_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    source_location: Mapped[str] = mapped_column(Text, nullable=False)
    source_verification_status: Mapped[str] = mapped_column(String(40), nullable=False)
    independent_validation_status: Mapped[str] = mapped_column(String(40), nullable=False)
    benchmark_reference: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
