from fastapi import APIRouter, Depends

from backend.app.api.deps import get_current_user
from backend.app.schemas.adsorption_science import (
    ClausiusClapeyronRequest,
    DualExponentialRequest,
    ErgunRequest,
    FreundlichRequest,
    LangmuirRequest,
)
from backend.app.services.adsorption_science import (
    clausius_clapeyron,
    dual_exponential_kinetics,
    ergun_pressure_drop,
    freundlich_isotherm,
    langmuir_isotherm,
)


router = APIRouter(prefix="/adsorption", tags=["adsorption-science"])


@router.post("/langmuir")
def run_langmuir(payload: LangmuirRequest, _user=Depends(get_current_user)):
    return langmuir_isotherm(payload.model_dump())


@router.post("/freundlich")
def run_freundlich(payload: FreundlichRequest, _user=Depends(get_current_user)):
    return freundlich_isotherm(payload.model_dump())


@router.post("/clausius-clapeyron")
def run_clausius(payload: ClausiusClapeyronRequest, _user=Depends(get_current_user)):
    return clausius_clapeyron(payload.model_dump())


@router.post("/dual-exponential")
def run_dual(payload: DualExponentialRequest, _user=Depends(get_current_user)):
    return dual_exponential_kinetics(payload.model_dump())


@router.post("/ergun-pressure-drop")
def run_ergun(payload: ErgunRequest, _user=Depends(get_current_user)):
    return ergun_pressure_drop(payload.model_dump())
