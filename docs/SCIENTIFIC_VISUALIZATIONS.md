# Scientific Visualization Workspace

## Entry point and use

Open **Scientific Visualizations** from the existing application sidebar. The
page is integrated into the authenticated application shell and keeps the
shared project and active-scenario selections. The Project page and Process
Designer can set the active scenario; the selection is retained per project
while navigating through the application, including between visualization
modules and Presentation Mode. Choose a module card to open it in the active
panel. The project/scenario selectors load owner-scoped scenario context and
persisted calculation history. Changing selectors only changes the current
exploration view; this page does not edit inputs or start calculations.

Use the mode selector to distinguish **Scientific Demonstration Mode**
(molecular/chemical illustrations and schematic process visuals) from
**Engineering Calculation Mode** (persisted calculation outputs and
project/scenario context). Illustrative values and backend calculation results
are not combined.

The **Enter Presentation Mode** control opens an immersive overlay. Select a
starting section before entering, then use Previous/Next, the section controls,
or the left/right arrow keys. Escape and Exit close presentation mode. The
full-screen control uses the browser Fullscreen API; browser denial is shown as
an error. Leaving presentation mode keeps the selected application project,
scenario, and module state.

## Modules and scientific status

| Module | What works | Evidence status and boundary |
|---|---|---|
| Molecular & Atomic Studio | Lazy-loaded Three.js CO2 ball-and-stick scene; linear O=C=O placement; double-bond sticks; labels; pointer rotation/zoom/pan; keyboard camera controls; play/pause/restart/speed | Established molecular geometry rendered as an illustration. Not molecular dynamics, quantum chemistry, or a validated trajectory. |
| Chemical Interaction Explorer | Select conceptual approach, adsorption, and desorption animation states; switch between TETA connectivity and generic PEI-like schematics | Illustrative only. TETA is shown as H2N-(CH2CH2-NH)2-CH2CH2-NH2 connectivity; the PEI network does not specify branching or molecular weight. No reaction products, bond formation, energy, or kinetics are calculated. |
| Animated Scientific Graphs | Select an existing calculation run and inspect independent numeric scalar outputs with known units where the result key defines them; inspect run ID/version, input hash, source metadata, assumptions, and warnings | Time-series charts are unavailable because persisted calculation records do not provide compatible x/y samples. The UI explicitly does not connect unrelated outputs or invent curves. Unknown units are labeled unavailable. |
| 3D Process Explorer | Rotate/zoom/pan a schematic adsorber, regenerator, and heat exchanger; select equipment by clicking the scene or using equipment buttons; inspect role, limitations, scenario context, missing inputs, and run availability | Schematic only. Equipment geometry and particles are not quantitative; no stream configuration, dimensions, pressure drop, residence time, heat duty, or performance are inferred. |
| Interactive Process Exploration | Select an existing project and scenario; inspect the scenario input snapshot, validation missing-input list, and persisted calculation runs | Read-only context. No exploration input is saved and no calculation is triggered by this module. |

### Literature material reference

Presentation Mode's Material Exploration section shows the project-recorded
meso-AC-TETA(30) values (274 m2/g BET area, 0.46 cc/g total pore volume, and
1.15 mmol/g after 5 h under the recorded laboratory TGA conditions), with DOI
10.1016/j.micromeso.2015.01.044. These are laboratory observations, not
industrial working capacity or pilot-scale performance. The source record does
not provide a verified table/page locator for this display. The project
acquisition and validation reports contain the source-status qualifications.

## Presentation sections

Presentation Mode reuses the molecular and chemical interaction components.
It also presents the selected scenario's persisted calculation records and
only persisted carbon-accounting/emissions runs. Run version, input hash,
method, warnings, source references, and missing inputs are displayed where
available. If no qualifying impact runs exist, the section reports that
condition rather than inventing results.

The final section retains the project governance decision:

> NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET
> DEFINITION.

## API and dependencies

The workspace reuses the frontend API client:

- `GET /api/process/projects/{project_id}/scenarios`
- `GET /api/process/projects/{project_id}/scenarios/{scenario_id}/calculations`

These requests use the same `fetch` wrapper as the rest of the authenticated
application, with `credentials: "include"` for the existing HTTP-only session
cookie. A protected API 401 clears the stale signed-in shell and returns the
user to sign-in with a session message; no public visualization route or
second authentication mechanism is used. Report exports also use this shared
client. The API's authentication dependency returns
`"Authentication is required."` when its access cookie is absent or invalid.

Three.js and its TypeScript definitions are used only by the lazy-loaded
`ScientificScenes` module. The main application can load without downloading
the 3D scene chunk until a molecular or process scene is opened. WebGL
initialization failure has an explicit non-WebGL information fallback.

## Accessibility, lifecycle, and known limitations

- Controls are native buttons/selects with visible focus styles and labels.
- Scene canvases can receive focus; OrbitControls support pointer interaction
  and keyboard camera movement.
- `prefers-reduced-motion` disables molecular and process animation and the
  conceptual CSS animations. Molecular animation controls are disabled when
  that preference is active.
- Scene animation frames, resize observers, OrbitControls listeners, renderer,
  geometries, materials, and label textures are disposed when the scene
  unmounts. Opening Presentation Mode unmounts the active workspace scene so
  it does not continue rendering underneath the overlay.
- The process view is not a validated simulation. The chart module currently
  displays persisted scalar outputs only; experimental isotherms, kinetics,
  breakthrough curves, and profiles remain unavailable without compatible
  source data.
- The interface has not been browser-automated or visually verified in this
  feature area in this delivery. A browser smoke check reached the existing
  authentication gate, where the configured API at `http://localhost:8000`
  was unavailable; the captured screenshot shows only that gate. Molecular,
  process, and presentation screens therefore remain unverified in a live
  authenticated browser session.
- The authentication failure reported for Presentation Mode was traced to
  protected scenario/calculation loads and the API's missing/invalid-session
  response. The client already included session cookies; the prior UI retained
  a stale authenticated shell after a protected 401. The client now clears
  user/project context and prompts for sign-in. A live authenticated browser
  request was not available to determine whether the reported session was
  expired or the cookie was absent, so the exact historical request cannot be
  independently reproduced here.

## Validation commands

Start the backend from the repository root in one PowerShell terminal. The
backend must have its database/API settings configured; no migration is needed
for this visualization change.

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend:

```powershell
Set-Location frontend
npm run dev
```

Open `http://localhost:5173`, sign in, and select **Scientific Visualizations**
in the existing sidebar.

Run validation from `frontend/`:

```powershell
npm test
npm run build
```

The frontend tests cover API behavior, project storage, and numeric-result
display rules. No backend code or database schema was changed for this
visualization work.

## Verification record

For this implementation:

- `npm test`: **13 passed, 0 failed**.
- `npm run build`: **passed** (TypeScript and Vite; 45 modules transformed).
  Vite reports a 518.80 kB minified lazy Three.js scene chunk above its 500 kB
  advisory threshold; the initial application chunk is 376.76 kB minified.
- PostgreSQL Alembic current/head: **20261125_05**; `alembic check` reported
  **No new upgrade operations detected**.
- Protected SHA-256 values match the approved baselines:
  - `data/raw/dataset.xlsx`:
    `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`
  - `data/processed/cleaned_dataset.csv`:
    `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b`
  - `data/processed/modeling_dataset.csv`:
    `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`

No backend test suite was rerun because this visualization implementation
changed no backend files. Component-level browser tests and live WebGL fallback
verification remain outstanding; the configured API was unavailable during the
browser smoke check.
