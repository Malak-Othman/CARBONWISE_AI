# Engineering Validation Report

## Test results

- Focused engineering tests: 17 passed.
- Full backend suite: 74 passed, 6 existing deprecation warnings.
- Frontend suite: 19 passed.
- Frontend production build: passed.
- PostgreSQL/Alembic revision: `20261127_07 (head)`.
- Pylance syntax check for `backend/app/services/engineering.py`: no syntax errors.

## Scientific validation

Mass balance:
- fraction sum tolerance `0.000001`
- negative and unsupported values are blocked
- no component mole conversion is inferred without molar masses

CO2 balance:
- closure tolerance `0.000001 kg/s`
- capture fractions must remain between zero and one
- product purity is accepted only from an explicit compatible composition

Adsorbent:
- matching units are required
- non-positive adsorption and negative regeneration capacities are blocked
- regeneration cannot exceed adsorption
- inventory requires a kg CO2/kg adsorbent basis

Energy:
- explicit boundary and reference-state metadata are required
- explicit positive mass-flow and heat-capacity inputs are required
- no temperature-only, enthalpy, loss, or recovery fabrication

Equipment:
- supported preliminary types only
- unsupported type and missing geometry/units block the result
- no final design factors or vendor margins are added

## Protected data

Protected dataset SHA-256 values remain:

- `data/raw/dataset.xlsx`: `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`
- `data/processed/cleaned_dataset.csv`: `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b`
- `data/processed/modeling_dataset.csv`: `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`

## Remaining external inputs

- Verified enthalpy/heat capacities, reference states, duty boundaries, losses, and recovery.
- Adsorption/desorption kinetics, breakthrough curves, mass-transfer coefficients, and cyclic data.
- Geometry, internals, pressure drop, fluid properties, corrosion allowances, and applicable sizing standards.
- Verified pilot or industrial operating conditions.
