from decimal import Decimal, InvalidOperation
from typing import Any


CO2_MOLAR_MASS_KG_PER_KMOL = Decimal("44.0095")


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def normalize_capacity_unit(unit: str | None) -> str:
    normalized = (unit or "").strip().casefold().replace("_", " ").replace("-", " ")
    return " ".join(normalized.split())


def capacity_to_mol_per_kg(value: Any, unit: str | None) -> tuple[Decimal | None, str | None]:
    number = _decimal(value)
    normalized = normalize_capacity_unit(unit)
    if number is None:
        return None, "capacity.value"
    if number < 0:
        return None, "capacity.nonnegative"

    factors = {
        "mmol/g": Decimal("1"),
        "mmol co2/g": Decimal("1"),
        "mmol co2 g-1": Decimal("1"),
        "mmol g-1": Decimal("1"),
        "mol/kg": Decimal("1"),
        "mol kg-1": Decimal("1"),
        "mol/g": Decimal("1000"),
        "µmol/g": Decimal("1") / Decimal("1000"),
        "umol/g": Decimal("1") / Decimal("1000"),
        "micromol/g": Decimal("1") / Decimal("1000"),
        "mg/g": Decimal("1") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "mg g-1": Decimal("1") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "kg/kg": Decimal("1000") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "kg co2/kg adsorbent": Decimal("1000") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "kgco2/kgadsorbent": Decimal("1000") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "g/g": Decimal("1000") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "g/kg": Decimal("1") / CO2_MOLAR_MASS_KG_PER_KMOL,
        "g kg-1": Decimal("1") / CO2_MOLAR_MASS_KG_PER_KMOL,
    }
    factor = factors.get(normalized)
    if factor is None:
        return None, f"capacity.unit.unsupported:{unit or ''}"
    return number * factor, None


def normalize_engineering_value(
    value: Any,
    unit: str | None,
    dimension: str,
) -> tuple[Decimal | None, str | None, list[str]]:
    number = _decimal(value)
    if number is None or unit is None or not unit.strip():
        return None, None, []

    normalized_unit = (
        unit.strip()
        .casefold()
        .replace("\u00b0", "deg")
        .replace("\u00b3", "3")
        .replace("\u00b2", "2")
        .replace("\u00b5", "u")
        .replace(" ", "")
        .replace("·", "")
        .replace("_", "")
        .replace("^", "")
        .replace("hour", "h")
        .replace("hours", "h")
        .replace("drybasis", "")
        .replace("wetbasis", "")
        .replace("dry", "")
        .replace("wet", "")
    )
    if dimension in {"mass_flow", "mass", "specific_energy"}:
        normalized_unit = normalized_unit.replace("co2captured", "").replace("co2", "")
    if dimension == "mass":
        normalized_unit = normalized_unit.replace("clinker", "")
    normalized_unit = normalized_unit.replace("cubic", "m")

    conversions: dict[str, dict[str, tuple[Decimal, Decimal, str, list[str]]]] = {
        "volume_fraction": {
            "vol%": (Decimal("0.01"), Decimal("0"), "mol/mol", [
                "Volume fraction is expressed as mole fraction under the ideal-gas-mixture assumption."
            ]),
            "volume%": (Decimal("0.01"), Decimal("0"), "mol/mol", [
                "Volume fraction is expressed as mole fraction under the ideal-gas-mixture assumption."
            ]),
            "mol%": (Decimal("0.01"), Decimal("0"), "mol/mol", []),
            "mol/mol": (Decimal("1"), Decimal("0"), "mol/mol", []),
            "ppmv": (Decimal("0.000001"), Decimal("0"), "mol/mol", [
                "ppmv is expressed as mole fraction under the ideal-gas-mixture assumption."
            ]),
            "ppm(v)": (Decimal("0.000001"), Decimal("0"), "mol/mol", [
                "ppmv is expressed as mole fraction under the ideal-gas-mixture assumption."
            ]),
        },
        "fraction": {
            "%": (Decimal("0.01"), Decimal("0"), "fraction", []),
            "percent": (Decimal("0.01"), Decimal("0"), "fraction", []),
            "fraction": (Decimal("1"), Decimal("0"), "fraction", []),
            "1": (Decimal("1"), Decimal("0"), "fraction", []),
            "-": (Decimal("1"), Decimal("0"), "fraction", [
                "A dash was used as the dimensionless unit in the source workbook."
            ]),
            "—": (Decimal("1"), Decimal("0"), "fraction", [
                "A dash was used as the dimensionless unit in the source workbook."
            ]),
        },
        "mass_fraction": {
            "wt%": (Decimal("0.01"), Decimal("0"), "kg/kg", []),
            "mass%": (Decimal("0.01"), Decimal("0"), "kg/kg", []),
            "kg/kg": (Decimal("1"), Decimal("0"), "kg/kg", []),
        },
        "mass_flow": {
            "kg/s": (Decimal("1"), Decimal("0"), "kg/s", []),
            "kg/h": (Decimal(1) / Decimal(3600), Decimal("0"), "kg/s", []),
            "t/h": (Decimal(1000) / Decimal(3600), Decimal("0"), "kg/s", []),
            "ton/h": (Decimal(1000) / Decimal(3600), Decimal("0"), "kg/s", []),
            "tonne/h": (Decimal(1000) / Decimal(3600), Decimal("0"), "kg/s", []),
            "kg/yr": (Decimal("1"), Decimal("0"), "kg/yr", []),
            "t/yr": (Decimal("1000"), Decimal("0"), "kg/yr", []),
            "ton/yr": (Decimal("1000"), Decimal("0"), "kg/yr", []),
            "tonne/yr": (Decimal("1000"), Decimal("0"), "kg/yr", []),
        },
        "molar_flow": {
            "mol/s": (Decimal("1"), Decimal("0"), "mol/s", []),
            "kmol/s": (Decimal("1000"), Decimal("0"), "mol/s", []),
            "kmol/h": (Decimal("1000") / Decimal(3600), Decimal("0"), "mol/s", []),
            "mol/h": (Decimal(1) / Decimal(3600), Decimal("0"), "mol/s", []),
        },
        "volumetric_flow": {
            "m3/s": (Decimal("1"), Decimal("0"), "m3/s", []),
            "m3/h": (Decimal(1) / Decimal(3600), Decimal("0"), "m3/s", []),
            "nm3/s": (Decimal("1"), Decimal("0"), "Nm3/s", [
                "Normal-volume basis is retained; no conversion to actual volume was made."
            ]),
            "nm3/h": (Decimal(1) / Decimal(3600), Decimal("0"), "Nm3/s", [
                "Normal-volume basis is retained; no conversion to actual volume was made."
            ]),
        },
        "temperature": {
            "k": (Decimal("1"), Decimal("0"), "K", []),
            "degc": (Decimal("1"), Decimal("273.15"), "K", []),
            "c": (Decimal("1"), Decimal("273.15"), "K", []),
            "degf": (Decimal(5) / Decimal(9), Decimal("255.3722222222222222222222222"), "K", []),
        },
        "pressure": {
            "pa": (Decimal("1"), Decimal("0"), "Pa", []),
            "pa(a)": (Decimal("1"), Decimal("0"), "Pa", []),
            "kpa": (Decimal("1000"), Decimal("0"), "Pa", []),
            "kpa(a)": (Decimal("1000"), Decimal("0"), "Pa", []),
            "mpa": (Decimal(1000000), Decimal("0"), "Pa", []),
            "bar": (Decimal(100000), Decimal("0"), "Pa", [
                "Absolute or gauge pressure basis is retained as stated and was not inferred."
            ]),
            "bar(a)": (Decimal(100000), Decimal("0"), "Pa", []),
            "bara": (Decimal(100000), Decimal("0"), "Pa", []),
            "atm": (Decimal("101325"), Decimal("0"), "Pa", [
                "Pressure basis is retained as stated and was not inferred."
            ]),
            "atm(a)": (Decimal("101325"), Decimal("0"), "Pa", []),
            "mbar": (Decimal("100"), Decimal("0"), "Pa", []),
        },
        "duration": {
            "s": (Decimal("1"), Decimal("0"), "s", []),
            "sec": (Decimal("1"), Decimal("0"), "s", []),
            "min": (Decimal("60"), Decimal("0"), "s", []),
            "h": (Decimal("3600"), Decimal("0"), "s", []),
            "hr": (Decimal("3600"), Decimal("0"), "s", []),
        },
        "mass": {
            "kg": (Decimal("1"), Decimal("0"), "kg", []),
            "t": (Decimal("1000"), Decimal("0"), "kg", []),
            "ton": (Decimal("1000"), Decimal("0"), "kg", []),
            "tonne": (Decimal("1000"), Decimal("0"), "kg", []),
            "kg/yr": (Decimal("1"), Decimal("0"), "kg/yr", []),
            "t/yr": (Decimal("1000"), Decimal("0"), "kg/yr", []),
            "ton/yr": (Decimal("1000"), Decimal("0"), "kg/yr", []),
            "tonne/yr": (Decimal("1000"), Decimal("0"), "kg/yr", []),
        },
        "power": {
            "w": (Decimal("1"), Decimal("0"), "W", []),
            "kw": (Decimal("1000"), Decimal("0"), "W", []),
            "mw": (Decimal(1000000), Decimal("0"), "W", []),
        },
        "energy": {
            "j": (Decimal("1"), Decimal("0"), "J", []),
            "kj": (Decimal("1000"), Decimal("0"), "J", []),
            "mj": (Decimal(1000000), Decimal("0"), "J", []),
            "gj": (Decimal(1000000000), Decimal("0"), "J", []),
            "kwh": (Decimal(3600000), Decimal("0"), "J", []),
        },
        "specific_energy": {
            "j/kg": (Decimal("1"), Decimal("0"), "J/kg", []),
            "kj/kg": (Decimal("1000"), Decimal("0"), "J/kg", []),
            "mj/kg": (Decimal(1000000), Decimal("0"), "J/kg", []),
            "gj/t": (Decimal(1000000), Decimal("0"), "J/kg", []),
            "gj/tco2": (Decimal(1000000), Decimal("0"), "J/kg", []),
            "kwh/t": (Decimal("3600"), Decimal("0"), "J/kg", []),
            "kwh/tco2": (Decimal("3600"), Decimal("0"), "J/kg", []),
        },
        "density": {
            "kg/m3": (Decimal("1"), Decimal("0"), "kg/m3", []),
        },
        "length": {
            "m": (Decimal("1"), Decimal("0"), "m", []),
            "cm": (Decimal("0.01"), Decimal("0"), "m", []),
            "mm": (Decimal("0.001"), Decimal("0"), "m", []),
            "um": (Decimal("0.000001"), Decimal("0"), "m", []),
            "nm": (Decimal("0.000000001"), Decimal("0"), "m", []),
        },
        "adsorption_capacity": {
            "mmol/g": (Decimal("1"), Decimal("0"), "mol/kg", []),
            "mol/kg": (Decimal("1"), Decimal("0"), "mol/kg", []),
        },
    }

    conversion = conversions.get(dimension, {}).get(normalized_unit)
    if conversion is None:
        return None, None, []
    factor, offset, target_unit, assumptions = conversion
    return number * factor + offset, target_unit, assumptions.copy()
