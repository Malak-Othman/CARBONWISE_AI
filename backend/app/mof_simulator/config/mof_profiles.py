"""MOF profile management, provenance tracking, and Langmuir fitting from experimental data."""

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional, Any
import json

from backend.app.mof_simulator.models.langmuir import fit_langmuir_isotherm, LangmuirFitResult


DATASET_PATH = Path(__file__).resolve().parent.parent / "data" / "mof_dataset.json"


@dataclass
class MOFProfile:
    """Complete MOF material profile with explicit data provenance."""
    id: str
    name: str
    chemical_formula: str
    data_type: str  # "experimental", "computational", "user_entered", "illustrative_assumption"
    source_doi: str
    source_citation: str
    measurement_temperature_K: float
    pressure_range_bar: List[float]

    # Langmuir parameters (fitted from experimental points or user-entered)
    q_max_mmol_g: float
    b_bar_inv: float
    langmuir_fit_r2: Optional[float] = None
    langmuir_fit_rmse: Optional[float] = None
    langmuir_provenance: str = "fitted_from_experimental_isotherm"

    # Structural properties
    bet_surface_area_m2_g: Optional[float] = None
    bet_status: str = "missing"
    pore_volume_cm3_g: Optional[float] = None
    pore_volume_status: str = "missing"
    pore_size_angstrom: Optional[float] = None
    pore_size_status: str = "missing"

    # Kinetics & thermal engineering parameters
    k_ldf_s_inv: float = 0.05
    delta_h_ads_kj_mol: float = 35.0
    max_regeneration_temp_K: float = 453.15
    recommended_regen_temp_K: float = 393.15
    pellet_density_kg_m3: float = 950.0
    heat_capacity_j_kg_k: float = 900.0
    engineering_provenance_warning: str = (
        "Illustrative / Placeholder Parameters — Replace with Experimental Data."
    )

    # Experimental isotherm points (if available)
    experimental_pressures_bar: List[float] = field(default_factory=list)
    experimental_uptakes_mmol_g: List[float] = field(default_factory=list)
    reference_details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def load_default_mof_profiles(dataset_path: Path = DATASET_PATH) -> Dict[str, MOFProfile]:
    """Load curated MOF profiles from JSON and fit Langmuir parameters to experimental points."""
    with open(dataset_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    profiles: Dict[str, MOFProfile] = {}
    for item in raw.get("mofs", []):
        iso = item.get("experimental_isotherm_298K", {})
        pts = iso.get("points", [])
        pressures = [float(p["p_bar"]) for p in pts]
        uptakes = [float(p["q_mmol_g"]) for p in pts]

        fit_res: Optional[LangmuirFitResult] = None
        if len(pressures) >= 3:
            fit_res = fit_langmuir_isotherm(pressures, uptakes)

        struct = item.get("structural_properties", {})
        bet = struct.get("bet_surface_area_m2_g", {})
        pv = struct.get("pore_volume_cm3_g", {})
        ps = struct.get("pore_size_angstrom", {})
        eng = item.get("engineering_assumptions", {})

        iso_class = iso.get("classification", "representative_anchor")
        lang_prov = (
            f"fitted_from_{iso_class}" if fit_res else "illustrative_assumption"
        )

        profile = MOFProfile(
            id=item["id"],
            name=item["name"],
            chemical_formula=item["chemical_formula"],
            data_type=item.get("data_type", "experimental"),
            source_doi=item.get("source_doi", "N/A"),
            source_citation=item.get("source_citation", "N/A"),
            measurement_temperature_K=float(item.get("measurement_temperature_K", 298.15)),
            pressure_range_bar=[float(x) for x in item.get("pressure_range_bar", [0.0, 1.0])],
            q_max_mmol_g=round(fit_res.q_max_mmol_g, 4) if fit_res else 4.0,
            b_bar_inv=round(fit_res.b_bar_inv, 4) if fit_res else 5.0,
            langmuir_fit_r2=round(fit_res.r_squared, 5) if fit_res else None,
            langmuir_fit_rmse=round(fit_res.rmse_mmol_g, 4) if fit_res else None,
            langmuir_provenance=lang_prov,
            bet_surface_area_m2_g=bet.get("value") if bet.get("value") is not None else bet.get("fallback_illustrative"),
            bet_status=bet.get("status", "missing"),
            pore_volume_cm3_g=pv.get("value") if pv.get("value") is not None else pv.get("fallback_illustrative"),
            pore_volume_status=pv.get("status", "missing"),
            pore_size_angstrom=ps.get("value") if ps.get("value") is not None else ps.get("fallback_illustrative"),
            pore_size_status=ps.get("status", "missing"),
            k_ldf_s_inv=float(eng.get("k_ldf_s_inv", 0.05)),
            delta_h_ads_kj_mol=float(eng.get("delta_h_ads_kj_mol", 35.0)),
            max_regeneration_temp_K=float(eng.get("max_regeneration_temp_K", 453.15)),
            recommended_regen_temp_K=float(eng.get("recommended_regen_temp_K", 393.15)),
            pellet_density_kg_m3=float(eng.get("pellet_density_kg_m3", 950.0)),
            heat_capacity_j_kg_k=float(eng.get("heat_capacity_j_kg_k", 900.0)),
            engineering_provenance_warning=eng.get(
                "warning",
                "Illustrative / Placeholder Parameters — Replace with Experimental Data.",
            ),
            experimental_pressures_bar=pressures,
            experimental_uptakes_mmol_g=uptakes,
            reference_details=item.get("reference_details", {}),
        )
        profiles[profile.id] = profile

    return profiles
