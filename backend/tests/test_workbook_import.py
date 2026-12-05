from io import BytesIO

from openpyxl import Workbook

from backend.app.services.engineering_data_access import eligible_imported_phase3_defaults
from backend.app.services.workbook_import import (
    imported_workbook_snapshot,
    inspect_engineering_workbook,
)
from backend.app.services.workbook_loader import WORKBOOK_PATH


def _workbook_bytes() -> bytes:
    workbook = Workbook()
    scenarios = workbook.active
    scenarios.title = "Scenario_Comparison"
    scenarios.append(["Scenario", "Capture target (%)", "Other inputs", "Purpose"])
    scenarios.append(["Conservative", 85, "Same as Base Case", "Lower capture target"])
    scenarios.append(["Base Case", 90, "Same as Base Case", "Reference"])
    scenarios.append(["High Capture", 95, "Same as Base Case", "Higher capture target"])

    plant = workbook.create_sheet("Plant_Flue_Gas")
    plant.append(["Input", "Value", "Unit", "Data status / note"])
    plant.append(["Industry", "Cement", None, "Selected case"])
    plant.append(["Operating hours", 8000, "hour/year", "Test input"])
    plant.append(["Flue gas flow rate", "unknown", "Nm3/hour", "Test input"])
    plant.append(["CO2 concentration", None, "vol% dry", "Assumed"])
    plant.append(["Unrecognized row", "keep me", None, None])

    notes = workbook.create_sheet("Data_Notes")
    notes.append(["Item", "Description"])
    notes.append(["Provenance", "Illustrative assumptions only"])

    unknown = workbook.create_sheet("Unrecognized Sheet")
    unknown.append(["Name", "Value"])
    unknown.append(["custom", 9])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def test_import_preview_maps_all_sheets_and_reports_invalid_missing_and_unmapped_fields():
    preview = inspect_engineering_workbook(
        _workbook_bytes(),
        "multi-sheet.xlsx",
        "dataset-id",
        "a" * 64,
    )

    assert preview["worksheet_count"] == 4
    assert preview["worksheets_read"] == 4
    assert [item["sheet_name"] for item in preview["worksheets"]] == [
        "Scenario_Comparison",
        "Plant_Flue_Gas",
        "Data_Notes",
        "Unrecognized Sheet",
    ]
    assert preview["recognized_field_count"] == 14
    assert preview["unmapped_field_count"] == 3
    assert preview["missing_value_count"] == 1
    assert preview["invalid_value_count"] == 1

    scenario_sheet = preview["worksheets"][0]
    assert scenario_sheet["row_count"] == 3
    assert scenario_sheet["field_count"] == 9
    assert [
        field["input_label"] for field in scenario_sheet["fields"][:3]
    ] == [
        "Conservative",
        "Conservative - Other inputs",
        "Conservative - Purpose",
    ]
    assert scenario_sheet["fields"][1]["value"] == "Same as Base Case"
    assert scenario_sheet["fields"][1]["calculation_compatibility"] == "metadata_only"

    plant_fields = preview["worksheets"][1]["fields"]
    assert plant_fields[1]["value"] == 8000
    assert plant_fields[1]["status"] == "mapped"
    assert plant_fields[2]["status"] == "invalid"
    assert plant_fields[3]["status"] == "missing"
    assert plant_fields[3]["calculation_compatibility"] == "process_basis_conversion"
    assert plant_fields[4]["status"] == "unmapped"


def test_snapshot_keeps_original_scenario_values_and_assumption_provenance():
    preview = inspect_engineering_workbook(
        _workbook_bytes(),
        "multi-sheet.xlsx",
        "dataset-id",
        "b" * 64,
    )
    snapshot = imported_workbook_snapshot(preview)

    assert snapshot["phase3_defaults"]["energy"]["operating_hours_per_year"] == 8000
    assert snapshot["worksheet_values"][0]["fields"][0]["value"] == 85
    assert snapshot["worksheet_values"][0]["fields"][0]["unit"] == "%"
    assert len(snapshot["unmapped_fields"]) == 3
    assert any(field["status"] == "invalid" for field in snapshot["review_fields"])
    assert any(
        field["classification"] == "engineering_assumption"
        for field in snapshot["worksheet_values"][1]["fields"]
        if field["label"] == "CO2 concentration"
    )


def test_snapshot_connects_aggregate_economic_inputs_without_inventing_base_year():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Economic_Assumptions"
    sheet.append(["Input", "Value", "Unit", "Data status / note"])
    sheet.append(["Currency", "USD", None, "Illustrative"])
    sheet.append(["Total Installed CAPEX", 25_000_000, "USD", "Illustrative"])
    sheet.append(["Annual Fixed OPEX", 2_000_000, "USD/year", "Illustrative"])
    environment = workbook.create_sheet("Environmental_Factors")
    environment.append(["Input", "Value", "Unit", "Data status / note"])
    environment.append([
        "Grid electricity emission factor",
        0.4,
        "kg CO2e/kWh",
        "Illustrative",
    ])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    preview = inspect_engineering_workbook(
        buffer.getvalue(),
        "economic-inputs.xlsx",
        "dataset-id",
        "c" * 64,
    )
    snapshot = imported_workbook_snapshot(preview)
    defaults = snapshot["phase3_defaults"]["tea"]

    assert defaults["currency"] == "USD"
    assert defaults["total_installed_capex"]["value"] == 25_000_000
    assert defaults["total_installed_capex"]["unit"] == "USD"
    assert defaults["total_installed_capex"]["base_year"] is None
    assert defaults["annual_fixed_opex"]["value"] == 2_000_000
    assert defaults["annual_fixed_opex"]["unit"] == "USD/year"
    assert defaults["annual_fixed_opex"]["base_year"] is None
    assert defaults["annual_fixed_opex"]["data_classification"] == "engineering_assumption"
    assert defaults["annual_fixed_opex"]["source"].startswith(
        "economic-inputs.xlsx / Economic_Assumptions row"
    )
    energy_defaults = snapshot["phase3_defaults"]["energy"]
    assert energy_defaults["electricity_emission_factor"]["unit"] == "kg CO2e/kWh"
    assert energy_defaults["electricity_emission_factor"]["reference_year"] is None
    assert energy_defaults["electricity_emission_factor"]["data_classification"] == (
        "engineering_assumption"
    )


def test_numbered_cement_workbook_maps_primary_flow_and_keeps_source_provenance():
    content = WORKBOOK_PATH.read_bytes()
    preview = inspect_engineering_workbook(
        content,
        WORKBOOK_PATH.name,
        "cement-dataset-id",
        "d" * 64,
    )
    snapshot = imported_workbook_snapshot(preview)

    flow = next(
        field
        for worksheet in snapshot["worksheet_values"]
        for field in worksheet["fields"]
        if field.get("source", {}).get("item_code") == "3.6a"
    )
    assert flow["value"].startswith("340,000")
    assert flow["mapped_value"] == 340_000
    assert "/h" in str(flow["unit"])
    assert flow["source"]["worksheet"] == "3_Plant_&_Flue_Gas"
    assert flow["source"]["column"] == "Design / Operating Value"
    assert flow["classification"] == "unverified_benchmark"
    assert snapshot["project_inputs"]["plant"]["normal_gas_flow"]["value"] == 340_000
    assert snapshot["project_inputs"]["plant"]["normal_gas_flow"]["unit"] == flow["unit"]

    excluded = next(
        worksheet
        for worksheet in snapshot["worksheet_values"]
        if worksheet["sheet_name"] == "6_ML_&_Validation_Data"
    )
    assert all(field["status"] == "unmapped" for field in excluded["fields"])
    assert snapshot["phase3_defaults"]["energy"]["specific_electricity_kwh_per_tonne_captured"]["value"] == 135


def test_legacy_phase3_defaults_allow_classified_inputs_and_block_benchmarks():
    imported = {
        "phase3_defaults": {
            "tea": {
                "plant_lifetime_years": 20,
                "currency": "USD",
                "total_installed_capex": {
                    "value": 25_000_000,
                    "unit": "USD",
                    "data_classification": "engineering_assumption",
                    "source_reference": "explicit test assumption",
                },
                "annual_fixed_opex": {
                    "value": 2_000_000,
                    "unit": "USD/year",
                    "data_classification": "unverified_benchmark",
                    "source_reference": "benchmark workbook",
                },
            },
            "carbon": {"capture_fraction": 0.9},
        },
        "worksheet_values": [
            {
                "fields": [
                    {
                        "target_field": "workbook_import.tea.project_lifetime",
                        "label": "Project Lifetime",
                        "classification": "engineering_assumption",
                    },
                    {
                        "target_field": "workbook_import.tea.currency",
                        "label": "Currency",
                        "classification": "user_input",
                    },
                    {
                        "target_field": "workbook_import.carbon.base_case",
                        "label": "Base Case",
                        "classification": "unverified_benchmark",
                    },
                ]
            }
        ],
    }

    assert eligible_imported_phase3_defaults(imported) == {
        "tea": {
            "plant_lifetime_years": 20,
            "currency": "USD",
            "total_installed_capex": {
                "value": 25_000_000,
                "unit": "USD",
                "data_classification": "engineering_assumption",
                "source_reference": "explicit test assumption",
            },
        }
    }
