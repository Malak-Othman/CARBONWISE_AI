import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from typing import Iterable

from openpyxl import Workbook

from backend.app.models.engineering import CalculationRun
from backend.app.models.process_design import ProcessScenario
from backend.app.models.project import Project


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_hash(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def engineering_run_is_stale(run: CalculationRun, scenario: ProcessScenario) -> bool:
    input_snapshot = getattr(run, "input_snapshot", None)
    if input_snapshot is None:
        return False
    expected = _canonical_hash(input_snapshot)
    if run.input_hash != expected:
        return True
    return False


def _run_rows(runs: Iterable[CalculationRun]) -> list[dict]:
    rows: list[dict] = []
    for run in runs:
        rows.append({
            "run_id": str(run.id),
            "calculation_type": run.calculation_type,
            "status": run.status,
            "calculation_version": run.calculation_version,
            "input_hash": run.input_hash,
            "created_at": run.created_at.isoformat(),
            "missing_inputs": "; ".join(run.missing_inputs),
            "warnings": "; ".join(run.warnings),
            "results": json.dumps(run.results, sort_keys=True, ensure_ascii=True),
            "assumptions": json.dumps(run.assumptions, sort_keys=True, ensure_ascii=True),
            "sources": json.dumps(run.sources, sort_keys=True, ensure_ascii=True),
        })
    return rows


def build_report_payload(
    project: Project,
    scenario: ProcessScenario,
    runs: list[CalculationRun],
    *,
    extended: dict | None = None,
) -> dict:
    extended = extended or {}
    engineering_rows = _run_rows(runs)
    for row, run in zip(engineering_rows, runs):
        row["stale"] = engineering_run_is_stale(run, scenario)
    return {
        "report_type": "engineering_calculation_trace",
        "generated_at": utc_timestamp(),
        "project": {
            "id": str(project.id),
            "name": project.name,
        },
        "scenario": {
            "id": str(scenario.id),
            "name": scenario.name,
            "input_snapshot": scenario.input_snapshot,
            "validation_report": scenario.validation_report,
        },
        "phase_3_ml_status": "NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION",
        "phase_5_ml_status": "EXPLORATORY — NOT SCIENTIFICALLY VALIDATED",
        "phase_6_engineering_status": "PRELIMINARY PROCESS DESIGN — NOT CERTIFIED INDUSTRIAL ENGINEERING",
        "runs": engineering_rows,
        "project_engineering_basis": extended.get("project_engineering_basis", {}),
        "adsorbents": extended.get("adsorbents", []),
        "optimization": extended.get("optimization", []),
        "uncertainty": extended.get("uncertainty", []),
        "tea": extended.get("tea", []),
        "carbon": extended.get("carbon", []),
        "pilot": extended.get("pilot", []),
        "ml": extended.get("ml", {}),
        "decision_reports": extended.get("decision_reports", []),
        "limitations": [
            "This report contains no independently recalculated values.",
            "It uses only persisted, versioned calculation-run results.",
            "Blocked results are incomplete and must not be interpreted as engineering performance.",
        ],
    }


def export_csv(
    project: Project,
    scenario: ProcessScenario,
    runs: list[CalculationRun],
    *,
    extended: dict | None = None,
) -> bytes:
    payload = build_report_payload(project, scenario, runs, extended=extended)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=[
        "generated_at", "project_id", "project_name", "scenario_id", "scenario_name",
        "phase_5_ml_status", "phase_6_engineering_status",
        "run_id", "calculation_type", "status", "calculation_version", "input_hash",
        "created_at", "missing_inputs", "warnings", "results", "assumptions", "sources", "stale",
    ])
    writer.writeheader()
    for row in payload["runs"]:
        writer.writerow({
            "generated_at": payload["generated_at"],
            "project_id": str(project.id),
            "project_name": project.name,
            "scenario_id": str(scenario.id),
            "scenario_name": scenario.name,
            "phase_5_ml_status": payload["phase_5_ml_status"],
            "phase_6_engineering_status": payload["phase_6_engineering_status"],
            **row,
        })
    return output.getvalue().encode("utf-8-sig")


def export_xlsx(
    project: Project,
    scenario: ProcessScenario,
    runs: list[CalculationRun],
    *,
    extended: dict | None = None,
) -> bytes:
    payload = build_report_payload(project, scenario, runs, extended=extended)
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Report Summary"
    summary.append(["CARBONWISE Engineering Report"])
    summary.append(["Generated at", payload["generated_at"]])
    summary.append(["Project ID", str(project.id)])
    summary.append(["Project name", project.name])
    summary.append(["Scenario ID", str(scenario.id)])
    summary.append(["Scenario name", scenario.name])
    summary.append(["ML governance status", payload["phase_3_ml_status"]])
    summary.append(["Phase 5 ML status", payload["phase_5_ml_status"]])
    summary.append(["Phase 6 engineering status", payload["phase_6_engineering_status"]])
    summary.append(["Limitations", *payload["limitations"]])

    trace = workbook.create_sheet("Calculation Runs")
    headers = (list(_run_rows(runs)[0].keys()) + ["stale"]) if runs else [
        "run_id", "calculation_type", "status", "calculation_version", "input_hash",
        "created_at", "missing_inputs", "warnings", "results", "assumptions", "sources", "stale",
    ]
    trace.append(headers)
    for row in payload["runs"]:
        trace.append([row[key] for key in headers])

    snapshot = workbook.create_sheet("Traceability")
    snapshot.append(["Parameter", "Value"])
    snapshot.append(["Scenario input snapshot", json.dumps(scenario.input_snapshot, sort_keys=True, ensure_ascii=True)])
    snapshot.append(["Scenario validation report", json.dumps(scenario.validation_report, sort_keys=True, ensure_ascii=True)])
    snapshot.append([
        "Project engineering basis",
        json.dumps(payload["project_engineering_basis"], sort_keys=True, ensure_ascii=True),
    ])
    engineering_basis = payload["project_engineering_basis"]
    if engineering_basis:
        basis_sheet = workbook.create_sheet("Engineering Basis")
        basis_sheet.append([
            "Parameter", "Scope", "Reported value", "Reported unit",
            "Normalized value", "Normalized unit", "State", "Classification",
            "Confidence", "Source file", "Worksheet", "Cell", "Issue",
        ])
        for observation in engineering_basis.get("observations", []):
            source = observation.get("source") or {}
            basis_sheet.append([
                observation.get("parameter") or observation.get("label"),
                observation.get("scope"),
                observation.get("raw_value"),
                observation.get("unit"),
                observation.get("normalized_value"),
                observation.get("normalized_unit"),
                observation.get("state"),
                observation.get("classification"),
                observation.get("confidence"),
                observation.get("dataset_filename"),
                source.get("worksheet"),
                source.get("cell"),
                observation.get("issue"),
            ])

    section_names = [
        ("Adsorbents", "adsorbents"),
        ("Optimization", "optimization"),
        ("Uncertainty", "uncertainty"),
        ("Techno-Economic", "tea"),
        ("Carbon Accounting", "carbon"),
        ("Pilot Plant", "pilot"),
        ("ML Governance", "ml"),
        ("Decision Reports", "decision_reports"),
    ]
    for sheet_name, key in section_names:
        section = payload[key]
        if not section:
            continue
        sheet = workbook.create_sheet(sheet_name)
        sheet.append(["Item", "Persisted JSON"])
        if isinstance(section, dict):
            for item_key, item_value in section.items():
                sheet.append([str(item_key), json.dumps(item_value, sort_keys=True, ensure_ascii=True)])
        else:
            for item in section:
                if isinstance(item, dict):
                    sheet.append([
                        str(item.get("id") or item.get("name") or item.get("objective") or "Persisted item"),
                        json.dumps(item, sort_keys=True, ensure_ascii=True),
                    ])
                else:
                    sheet.append(["Persisted item", json.dumps(item, sort_keys=True, ensure_ascii=True)])

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def _pdf_text_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def export_pdf(
    project: Project,
    scenario: ProcessScenario,
    runs: list[CalculationRun],
    *,
    extended: dict | None = None,
) -> bytes:
    payload = build_report_payload(project, scenario, runs, extended=extended)
    lines = [
        "CARBONWISE Engineering Report",
        f"Generated at: {payload['generated_at']}",
        f"Project: {project.name} ({project.id})",
        f"Scenario: {scenario.name} ({scenario.id})",
        f"ML governance: {payload['phase_3_ml_status']}",
        f"Phase 5 ML: {payload['phase_5_ml_status']}",
        f"Phase 6 engineering: {payload['phase_6_engineering_status']}",
        "",
    ]
    basis = payload["project_engineering_basis"]
    if basis:
        lines.extend([
            "Project Engineering Basis:",
            f"Revision: {basis.get('revision', 'unavailable')}",
            f"Datasets: {len(basis.get('datasets', []))}",
            f"State counts: {json.dumps(basis.get('state_counts', {}), sort_keys=True)}",
            (
                "Detailed input values, classifications, and source locations are "
                "included in the XLSX Engineering Basis sheet."
            ),
            "",
        ])
    if not runs:
        lines.extend(["No calculation runs are available.", "This is an incomplete transparent report.", ""])
    for index, run in enumerate(runs):
        stale = bool(payload["runs"][index]["stale"])
        lines.extend([
            f"Run ID: {run.id}",
            f"Calculation: {run.calculation_type}",
            f"Status: {run.status}",
            f"Stale: {'yes' if stale else 'no'}",
            f"Version: {run.calculation_version}",
            f"Input SHA-256: {run.input_hash}",
            f"Results: {json.dumps(run.results, sort_keys=True, ensure_ascii=True)}",
            f"Missing: {'; '.join(run.missing_inputs) or 'None'}",
            f"Warnings: {'; '.join(run.warnings) or 'None'}",
            f"Method: {json.dumps(run.method, sort_keys=True, ensure_ascii=True)}",
            f"Assumptions: {json.dumps(run.assumptions, sort_keys=True, ensure_ascii=True)}",
            f"Sources: {json.dumps(run.sources, sort_keys=True, ensure_ascii=True)}",
            "",
        ])
    section_names = [
        ("Adsorbents", "adsorbents"),
        ("Optimization", "optimization"),
        ("Uncertainty", "uncertainty"),
        ("Techno-Economic", "tea"),
        ("Carbon Accounting", "carbon"),
        ("ML Governance", "ml"),
        ("Decision Reports", "decision_reports"),
    ]
    for title, key in section_names:
        section = payload[key]
        if not section:
            continue
        lines.extend([f"{title}:", json.dumps(section, sort_keys=True, ensure_ascii=True), ""])
    lines.extend(payload["limitations"])

    stream_lines = ["BT", "/F1 10 Tf", "40 790 Td", "12 TL"]
    for line in lines:
        for start in range(0, len(line), 95):
            chunk = line[start:start + 95]
            stream_lines.extend([f"({_pdf_text_escape(chunk)}) Tj", "T*"])
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1", "replace")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)
