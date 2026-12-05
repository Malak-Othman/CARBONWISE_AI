from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.engineering_equation import (
    EngineeringEquationRecord,
    EngineeringEquationSource,
    EngineeringEquationSourceLink,
)


def import_equation_catalog(
    session: Session,
    sources: Sequence[Mapping[str, Any]],
    equations: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    """Insert new catalog records without overwriting reviewed records."""
    inserted_sources = 0
    inserted_equations = 0
    inserted_links = 0

    for source_data in sources:
        source_id = str(source_data["source_id"])
        if session.get(EngineeringEquationSource, source_id) is None:
            session.add(EngineeringEquationSource(**dict(source_data)))
            inserted_sources += 1

    for equation_data in equations:
        values = dict(equation_data)
        links = values.pop("sources")
        equation_id = str(values["equation_id"])
        if session.get(EngineeringEquationRecord, equation_id) is None:
            session.add(EngineeringEquationRecord(**values))
            inserted_equations += 1
        for link_data in links:
            link_values = {
                "equation_id": equation_id,
                **dict(link_data),
            }
            link_key = (equation_id, str(link_values["source_id"]))
            if session.get(EngineeringEquationSourceLink, link_key) is None:
                session.add(EngineeringEquationSourceLink(**link_values))
                inserted_links += 1

    session.flush()
    return {
        "sources": inserted_sources,
        "equations": inserted_equations,
        "source_links": inserted_links,
    }


def equation_records_for_ids(
    session: Session, equation_ids: Sequence[str]
) -> list[dict[str, Any]]:
    if not equation_ids:
        return []

    records = list(
        session.scalars(
            select(EngineeringEquationRecord).where(
                EngineeringEquationRecord.equation_id.in_(set(equation_ids))
            )
        )
    )
    if not records:
        return []

    links = list(
        session.scalars(
            select(EngineeringEquationSourceLink).where(
                EngineeringEquationSourceLink.equation_id.in_(
                    [record.equation_id for record in records]
                )
            )
        )
    )
    source_ids = {link.source_id for link in links}
    sources = {
        source.source_id: source
        for source in session.scalars(
            select(EngineeringEquationSource).where(
                EngineeringEquationSource.source_id.in_(source_ids)
            )
        )
    }
    links_by_equation: dict[str, list[EngineeringEquationSourceLink]] = {}
    for link in links:
        links_by_equation.setdefault(link.equation_id, []).append(link)

    result: list[dict[str, Any]] = []
    for record in records:
        source_records = []
        for link in links_by_equation.get(record.equation_id, []):
            source = sources.get(link.source_id)
            if source is None:
                continue
            source_records.append(
                {
                    "source_id": source.source_id,
                    "title": source.title,
                    "authors": source.authors,
                    "publication_year": source.publication_year,
                    "publisher": source.publisher,
                    "doi": source.doi,
                    "url": source.url,
                    "license": source.license,
                    "retrieval_status": source.retrieval_status,
                    "retrieved_and_inspected": source.retrieved_and_inspected,
                    "source_location": link.source_location,
                    "source_verification_status": link.source_verification_status,
                    "independent_validation_status": link.independent_validation_status,
                    "benchmark_reference": link.benchmark_reference,
                }
            )
        result.append(
            {
                "equation_id": record.equation_id,
                "domain": record.domain,
                "subdomain": record.subdomain,
                "name": record.name,
                "formula": record.formula,
                "formula_notation": record.formula_notation,
                "variables": record.variables,
                "required_inputs": record.required_inputs,
                "calculated_outputs": record.calculated_outputs,
                "engineering_purpose": record.engineering_purpose,
                "applicable_technology": record.applicable_technology,
                "workflow_stages": record.workflow_stages,
                "assumptions": record.assumptions,
                "validity_range": record.validity_range,
                "limitations": record.limitations,
                "implementation_path": record.implementation_path,
                "implementation_function": record.implementation_function,
                "validation_status": record.validation_status,
                "evidence": record.evidence,
                "version": record.version,
                "sources": source_records,
            }
        )
    return result
