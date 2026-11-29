# Final Delivery Checklist

## Complete

- Authentication and project/scenario ownership.
- Process and engineering calculations.
- MP7 scientific foundation.
- MP8 adsorbent, governance, uncertainty, and decision surfaces.
- Scientific ML workflow infrastructure.
- Phase 3 TEA and carbon accounting.
- Scientific Visualization hub.
- Scenario-owned trace reports.
- CSV/XLSX/PDF exports.
- Protected-dataset integrity checks.

## Blocked

- Predictive model approval and deployment.
- Source-verified industrial process optimization.
- Validated equipment design.
- Full lifecycle assessment.
- Dynamic process simulation.
- DFT/molecular dynamics.

## Delivery commands

```powershell
python -m pip install -r requirements.txt
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
cd frontend
npm install
npm run dev
```
