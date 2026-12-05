import hashlib
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook

from backend.app.services.engineering_data_extraction import interpret_engineering_data
from backend.app.services.units import normalize_engineering_value
from backend.app.services.workbook_loader import WORKBOOK_PATH


def test_normalize_engineering_units_without_changing_original_basis():
    fraction, fraction_unit, assumptions = normalize_engineering_value(
        Decimal("18.5"),
        "vol%",
        "volume_fraction",
    )
    assert fraction == Decimal("0.185")
    assert fraction_unit == "mol/mol"
    assert "ideal-gas-mixture assumption" in assumptions[0]

    flow, flow_unit, flow_assumptions = normalize_engineering_value(
        Decimal("340000"),
        "Nm3/h",
        "volumetric_flow",
    )
    assert abs(flow - Decimal(340000) / Decimal(3600)) < Decimal("1e-25")
    assert flow_unit == "Nm3/s"
    assert "no conversion to actual volume" in flow_assumptions[0]

    temperature, temperature_unit, _ = normalize_engineering_value(
        Decimal("0"),
        "°C",
        "temperature",
    )
    assert temperature == Decimal("273.15")
    assert temperature_unit == "K"


def test_supplied_workbook_is_interpreted_with_cells_units_and_reference_classification():
    content = WORKBOOK_PATH.read_bytes()
    result = interpret_engineering_data(
        content,
        WORKBOOK_PATH.name,
        "xlsx",
        hashlib.sha256(content).hexdigest(),
    )

    assert result["status"] == "completed_with_warnings"
    assert len(result["worksheet_names"]) == 8
    assert result["worksheet_names"][0] == "Cover_&_References"
    plant_sheet = next(
        sheet for sheet in result["worksheets"]
        if sheet["sheet_name"] == "3_Plant_&_Flue_Gas"
    )
    assert plant_sheet["header_rows"] == [4]
    assert "A1:F1" in plant_sheet["merged_ranges"]

    flow = next(
        field for field in result["parameters"]
        if field["source"]["worksheet"] == "3_Plant_&_Flue_Gas"
        and field["parameter"] == "normal_gas_flow_rate"
    )
    assert flow["raw_value"] == "340,000 (Nominal: 94.4 Nm³/s)"
    assert flow["parsed_value"] == 340_000
    assert flow["unit"] == "Nm³/h"
    assert abs(flow["normalized_value"] - 340_000 / 3600) < 1e-12
    assert flow["normalized_unit"] == "Nm3/s"
    assert flow["source"]["cell"] == "C16"
    assert flow["classification"] == "unverified_benchmark"

    co2 = next(
        field for field in result["parameters"]
        if field["source"]["worksheet"] == "3_Plant_&_Flue_Gas"
        and field["parameter"] == "co2_mole_fraction"
    )
    assert co2["normalized_value"] is None
    assert [item["basis"] for item in co2["alternatives"]] == ["wet", "dry"]
    assert co2["status"] == "ambiguous"
    assert "single explicit basis" in result["missing_required_inputs"][0]

    hours = next(
        field for field in result["parameters"]
        if field["parameter"] == "operating_hours_per_year"
    )
    assert hours["parsed_value"] == 8000
    assert hours["source"]["cell"] == "E7"

    research_sheet = next(
        sheet for sheet in result["worksheets"]
        if sheet["sheet_name"] == "6_ML_&_Validation_Data"
    )
    assert research_sheet["excluded"] is True
    assert research_sheet["parameter_count"] == 0
    assert all(
        candidate["status"] == "review_required"
        and candidate["classification"] == "unverified_benchmark"
        for candidate in result["stream_candidates"]
    )


def test_csv_reconstructs_only_a_complete_explicit_user_stream():
    content = (
        "Industry,Stream Name,Composition Basis,Composition Complete,"
        "Gas Flow Rate (Nm3/h),CO2 (mol%),N2 (mol%)\n"
        "Cement,Preheater stack,dry,true,3600,18,82\n"
    ).encode()
    result = interpret_engineering_data(
        content,
        "plant-stream.csv",
        "csv",
        hashlib.sha256(content).hexdigest(),
    )

    assert result["status"] == "completed_with_warnings"
    assert any(
        field["parameter"] == "industry" and field["raw_value"] == "Cement"
        for field in result["parameters"]
    )
    candidate = result["stream_candidates"][0]
    assert candidate["name"] == "Preheater stack"
    assert candidate["industry_code"] == "cement"
    assert candidate["composition_basis"] == "dry"
    assert candidate["composition_complete"] is True
    assert candidate["composition_sum"] == 1.0
    assert candidate["status"] == "ready_for_project_record"
    assert candidate["classification"] == "user_input"
    assert candidate["flow"][0]["normalized_value"] == 1.0


def test_xlsx_multirow_merged_headers_reconstruct_a_named_stream():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Plant Streams"
    sheet.append(["Stream information", None, "Gas composition", None, "Operating data", None, None])
    sheet.merge_cells("A1:B1")
    sheet.merge_cells("C1:D1")
    sheet.merge_cells("E1:G1")
    sheet.append([
        "Stream Name",
        "Industry",
        "CO2 (mol%)",
        "N2 (mol%)",
        "Gas Flow Rate (Nm3/h)",
        "Composition Basis",
        "Composition Complete",
    ])
    sheet.append(["Kiln stack", "Cement", 18, 82, 3600, "dry", True])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    content = buffer.getvalue()

    result = interpret_engineering_data(
        content,
        "plant-streams.xlsx",
        "xlsx",
        hashlib.sha256(content).hexdigest(),
    )
    worksheet = result["worksheets"][0]
    assert worksheet["header_rows"] == [1, 2]
    assert worksheet["merged_ranges"] == ["A1:B1", "C1:D1", "E1:G1"]
    candidate = result["stream_candidates"][0]
    assert candidate["name"] == "Kiln stack"
    assert candidate["industry_code"] == "cement"
    assert candidate["composition_basis"] == "dry"
    assert candidate["status"] == "ready_for_project_record"
