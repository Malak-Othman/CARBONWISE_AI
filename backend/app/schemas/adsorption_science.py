from typing import Any

from backend.app.schemas.auth import StrictModel


class LangmuirRequest(StrictModel):
    qmax: float
    qmax_unit: str
    K: float
    K_unit: str
    pressure: float
    pressure_unit: str
    temperature: float | None = None
    temperature_unit: str | None = None
    source: str


class FreundlichRequest(StrictModel):
    K: float
    K_unit: str
    n: float
    pressure: float
    pressure_unit: str
    capacity_unit: str
    source: str


class ClausiusClapeyronRequest(StrictModel):
    pressure1: float
    pressure2: float
    pressure_unit: str
    temperature1: float
    temperature2: float
    temperature_unit: str
    isosteric_heat: float
    heat_unit: str
    source: str


class DualExponentialRequest(StrictModel):
    qe: float
    D1: float
    K1: float
    K1_unit: str
    D2: float
    K2: float
    K2_unit: str
    time: float
    time_unit: str
    capacity_unit: str
    source: str


class ErgunRequest(StrictModel):
    bed_length: float
    particle_diameter: float
    superficial_velocity: float
    bed_porosity: float
    gas_viscosity: float
    gas_density: float
    source: str
