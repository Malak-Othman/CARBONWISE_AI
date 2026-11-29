# Engineering Core Completion Report

## Status summary

The existing engineering core and Process Designer were extended rather than replaced. No database reset or scientific dataset change was performed.

## Implemented

- COMPLETE: mass-fraction component flow accounting.
- COMPLETE: explicit unit conversion for supported mass-flow units.
- COMPLETE: CO2 inlet, captured, outlet, recovery, removal efficiency, and CO2 balance closure.
- COMPLETE: molar-flow and mole-fraction calculations when explicit component molar masses are supplied.
- COMPLETE: explicit CO2 product purity from a supplied product composition.
- COMPLETE: adsorbent working capacity and preliminary inventory.
- COMPLETE: adsorption-cycle and regeneration-cycle accounting where required inputs exist.
- COMPLETE: explicitly supported adsorbent capacity-loss calculation.
- COMPLETE: sensible heating/cooling duty and MJ/t CO2 where explicit inputs exist.
- COMPLETE: preliminary adsorption-column, heat-exchanger, compressor, and pump sizing.
- COMPLETE: executable steady-state process-run sequence for mass balance and CO2 capture.
- COMPLETE: persisted calculation runs with input snapshots and SHA-256 input hashes.
- COMPLETE: Process Designer controls and traceable JSON engineering-input panel.

## Partial or blocked

- PARTIAL: regeneration duty; only explicitly supplied sensible-duty terms are supported.
- BLOCKED BY MISSING VERIFIED INPUTS: full enthalpy/desorption/vaporization/loss/recovery duty.
- PARTIAL: equipment sizing; only basic dimensional and power equations are implemented.
- BLOCKED BY MISSING VERIFIED INPUTS: pressure vessels, internals, pressure-drop design, vendor methods, corrosion, safety factors, and final mechanical designs.
- BLOCKED BY MISSING VERIFIED INPUTS: adsorption breakthrough, kinetics, mass transfer, validated cyclic performance, and degradation models.
- NOT IMPLEMENTED: dynamic process simulation and a validated digital twin.

## Data integrity

The database remains at `20261127_07 (head)`. No MP1-MP8 migration was reset or replaced. The raw and processed scientific dataset hashes remain unchanged.

## Changed implementation areas

- `backend/app/services/engineering.py`
- `backend/app/schemas/engineering.py`
- `backend/app/api/engineering.py`
- `frontend/src/api.ts`
- `frontend/src/ProcessDesigner.tsx`
- `backend/tests/test_engineering.py`
