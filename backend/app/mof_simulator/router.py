"""FastAPI router and WebSocket endpoint for the integrated MOF CO2 Capture Simulator."""

import asyncio
import contextlib
import json
import time
from typing import Set

from fastapi import APIRouter, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from backend.app.mof_simulator.config.mof_profiles import MOFProfile
from backend.app.mof_simulator.models.langmuir import generate_isotherm_curve, langmuir_uptake_at_T
from backend.app.mof_simulator.simulation.simulation_engine import SimulationEngine

router = APIRouter(prefix="/mof-simulator", tags=["mof-simulator"])

engine = SimulationEngine()
connected_clients: Set[WebSocket] = set()


async def broadcast_snapshot(snap: dict) -> None:
    if not connected_clients:
        return
    payload = json.dumps(snap)
    stale = []
    for ws in list(connected_clients):
        try:
            await ws.send_text(payload)
        except Exception:
            stale.append(ws)
    for ws in stale:
        connected_clients.discard(ws)


@router.get("/state")
async def get_state() -> JSONResponse:
    return JSONResponse(engine.get_snapshot().to_dict())


@router.get("/mofs")
async def get_mofs() -> JSONResponse:
    mofs_data = {}
    for mof_id, profile in engine.mof_profiles.items():
        d = profile.to_dict()
        d["fitted_curve_298K"] = generate_isotherm_curve(
            q_max_mmol_g=profile.q_max_mmol_g,
            b_ref_bar_inv=profile.b_bar_inv,
            temp_K=profile.measurement_temperature_K,
            t_ref_K=profile.measurement_temperature_K,
            delta_h_ads_kj_mol=profile.delta_h_ads_kj_mol,
            p_min_bar=0.0,
            p_max_bar=max(1.0, profile.pressure_range_bar[1]),
        )
        mofs_data[mof_id] = d
    return JSONResponse({"mofs": mofs_data, "selected_mof_id": engine.config.selected_mof_id})


@router.post("/mofs")
async def upsert_mof(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        mof_id = str(body.get("id") or body["name"].lower().replace(" ", "_").replace("-", "_"))
        q_max = float(body["q_max_mmol_g"])
        b_val = float(body["b_bar_inv"])
        if q_max <= 0 or b_val <= 0:
            return JSONResponse({"error": "q_max and b must be positive."}, status_code=400)

        profile = MOFProfile(
            id=mof_id,
            name=str(body["name"]),
            chemical_formula=str(body.get("chemical_formula", "User-Defined MOF")),
            data_type="user_entered",
            source_doi=str(body.get("source_doi", "User-entered parameters")),
            source_citation=str(body.get("source_citation", "Manual user entry")),
            measurement_temperature_K=float(body.get("measurement_temperature_K", 298.15)),
            pressure_range_bar=[0.0, float(body.get("p_max_bar", 1.0))],
            q_max_mmol_g=q_max,
            b_bar_inv=b_val,
            langmuir_provenance="user_entered",
            bet_surface_area_m2_g=float(body["bet_surface_area_m2_g"]) if body.get("bet_surface_area_m2_g") else None,
            bet_status="user_entered" if body.get("bet_surface_area_m2_g") else "missing",
            pore_volume_cm3_g=float(body["pore_volume_cm3_g"]) if body.get("pore_volume_cm3_g") else None,
            pore_volume_status="user_entered" if body.get("pore_volume_cm3_g") else "missing",
            pore_size_angstrom=float(body["pore_size_angstrom"]) if body.get("pore_size_angstrom") else None,
            pore_size_status="user_entered" if body.get("pore_size_angstrom") else "missing",
            k_ldf_s_inv=float(body.get("k_ldf_s_inv", 0.05)),
            delta_h_ads_kj_mol=float(body.get("delta_h_ads_kj_mol", 35.0)),
            max_regeneration_temp_K=float(body.get("max_regeneration_temp_C", 180.0)) + 273.15,
            recommended_regen_temp_K=float(body.get("recommended_regen_temp_C", 120.0)) + 273.15,
            engineering_provenance_warning="User-entered parameters — verify against experimental measurements.",
        )
        engine.mof_profiles[mof_id] = profile
        if body.get("select", True):
            engine.update_parameters({"selected_mof_id": mof_id})
        snap = engine.get_snapshot().to_dict()
        await broadcast_snapshot(snap)
        return JSONResponse({"status": "ok", "mof": profile.to_dict(), "snapshot": snap})
    except (KeyError, ValueError, TypeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@router.get("/isotherm/{mof_id}")
async def get_isotherm(mof_id: str, request: Request) -> JSONResponse:
    if mof_id not in engine.mof_profiles:
        return JSONResponse({"error": "MOF not found"}, status_code=404)

    profile = engine.mof_profiles[mof_id]
    temp_C = float(request.query_params.get("temp_C", engine.config.pretreatment.outlet_temp_C))
    p_max = float(request.query_params.get("p_max", max(1.0, profile.pressure_range_bar[1])))
    p_co2_op = float(
        request.query_params.get(
            "p_op",
            engine.config.flue_gas.inlet_pressure_bar * engine.config.flue_gas.co2_mole_fraction,
        )
    )
    temp_K = temp_C + 273.15

    curve = generate_isotherm_curve(
        q_max_mmol_g=profile.q_max_mmol_g,
        b_ref_bar_inv=profile.b_bar_inv,
        temp_K=temp_K,
        t_ref_K=profile.measurement_temperature_K,
        delta_h_ads_kj_mol=profile.delta_h_ads_kj_mol,
        p_min_bar=0.0,
        p_max_bar=p_max,
    )
    curve_ref = generate_isotherm_curve(
        q_max_mmol_g=profile.q_max_mmol_g,
        b_ref_bar_inv=profile.b_bar_inv,
        temp_K=profile.measurement_temperature_K,
        t_ref_K=profile.measurement_temperature_K,
        delta_h_ads_kj_mol=profile.delta_h_ads_kj_mol,
        p_min_bar=0.0,
        p_max_bar=p_max,
    )
    q_op = langmuir_uptake_at_T(
        pressure_bar=max(0.0, p_co2_op),
        temp_K=temp_K,
        q_max_mmol_g=profile.q_max_mmol_g,
        b_ref_bar_inv=profile.b_bar_inv,
        t_ref_K=profile.measurement_temperature_K,
        delta_h_ads_kj_mol=profile.delta_h_ads_kj_mol,
    )
    return JSONResponse({
        "mof_id": mof_id,
        "mof_name": profile.name,
        "temp_C": temp_C,
        "ref_temp_K": profile.measurement_temperature_K,
        "p_op_bar": round(p_co2_op, 4),
        "q_op_mmol_g": round(float(q_op), 4),
        "curve": curve,
        "curve_ref_298K": curve_ref,
        "experimental_pressures_bar": profile.experimental_pressures_bar,
        "experimental_uptakes_mmol_g": profile.experimental_uptakes_mmol_g,
        "fit_r2": profile.langmuir_fit_r2,
        "fit_rmse": profile.langmuir_fit_rmse,
        "langmuir_provenance": profile.langmuir_provenance,
    })


@router.post("/control")
async def control_simulation(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        action = body.get("action")
        if action == "start":
            engine.start()
        elif action == "pause":
            engine.pause()
        elif action == "resume":
            engine.resume()
        elif action == "reset":
            engine.reset()
        elif action == "switch":
            engine.manual_switch()
        else:
            return JSONResponse({"error": f"Unknown action '{action}'"}, status_code=400)

        snap = engine.get_snapshot().to_dict()
        await broadcast_snapshot(snap)
        return JSONResponse({"status": "ok", "snapshot": snap})
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@router.post("/parameters")
async def update_parameters(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        warnings = engine.update_parameters(body)
        snap = engine.get_snapshot().to_dict()
        await broadcast_snapshot(snap)
        return JSONResponse({"status": "ok", "warnings": warnings, "snapshot": snap})
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@router.get("/config")
async def get_config() -> JSONResponse:
    cfg = engine.config
    return JSONResponse({
        "flow_rate_nm3_h": cfg.flue_gas.flow_rate_nm3_h,
        "co2_mole_fraction": cfg.flue_gas.co2_mole_fraction,
        "inlet_temp_C": cfg.flue_gas.inlet_temp_C,
        "inlet_pressure_bar": cfg.flue_gas.inlet_pressure_bar,
        "outlet_temp_C": cfg.pretreatment.outlet_temp_C,
        "bed_length_m": cfg.bed.bed_length_m,
        "bed_diameter_m": cfg.bed.bed_diameter_m,
        "adsorbent_mass_kg": cfg.bed.adsorbent_mass_kg,
        "regeneration_temp_C": cfg.cycle.regeneration_temp_C,
        "regeneration_duration_s": cfg.cycle.regeneration_duration_s,
        "saturation_switch_pct": cfg.cycle.saturation_switch_pct,
        "breakthrough_threshold_ratio": cfg.cycle.breakthrough_threshold_ratio,
        "speed_multiplier": cfg.speed_multiplier,
        "selected_mof_id": cfg.selected_mof_id,
    })


@router.websocket("/ws")
async def ws_simulation(websocket: WebSocket) -> None:
    await websocket.accept()
    connected_clients.add(websocket)
    try:
        await websocket.send_text(json.dumps(engine.get_snapshot().to_dict()))
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        connected_clients.discard(websocket)
    except Exception:
        connected_clients.discard(websocket)


async def simulation_loop() -> None:
    """Background simulation ticker running at ~5 Hz, scaling dt by speed_multiplier."""
    tick_interval_s = 0.2
    while True:
        t0 = time.perf_counter()
        if engine.running and not engine.paused:
            dt_sim = tick_interval_s * engine.config.speed_multiplier * 2.5
            snap = await asyncio.to_thread(lambda: engine.step(dt_s=dt_sim).to_dict())
            await broadcast_snapshot(snap)
        elapsed = time.perf_counter() - t0
        await asyncio.sleep(max(0.01, tick_interval_s - elapsed))


@contextlib.asynccontextmanager
async def mof_simulator_lifespan(app: FastAPI):
    task = asyncio.create_task(simulation_loop())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
