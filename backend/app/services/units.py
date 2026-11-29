from decimal import Decimal, InvalidOperation
from typing import Any


CO2_MOLAR_MASS_KG_PER_KMOL = Decimal("44.01")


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
