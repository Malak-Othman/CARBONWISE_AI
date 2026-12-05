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
| Animated Scientific Graphs | Select an existing calculation run, chart numeric scalar outputs grouped by a known shared unit, and inspect run ID/version, input hash, source metadata, assumptions, and warnings | Time-series charts remain unavailable because persisted calculation records do not provide compatible x/y samples. The UI does not connect unlike units or invent curves. Unknown units remain visible as scalar values but are not charted. |
| 3D Process Explorer | Rotate/zoom/pan a scenario-aware equipment arrangement; supported adsorption, absorption, and membrane technologies show their own equipment; select equipment, switch simplified/detailed geometry, and pause/play illustrative flow | Geometry and motion are illustrative, not to scale. Unclassified technologies show a generic capture unit rather than unrelated equipment. No dimensions, pressure drop, residence time, heat duty, or performance are inferred. |
| Interactive Process Flow | View a selectable, keyboard-accessible PFD for the selected technology/configuration; inspect recorded feed composition/conditions and values from ready persisted mass-balance, capture, energy, and equipment runs; export visible process values as CSV | Stream values are shown only when present in inputs or ready runs. Temperature/pressure or liquid streams that are not recorded are identified as unavailable; no compression, transport, storage, or destination is assumed. |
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

## Engineering-module visualizations

Module visuals are embedded in their existing workflows; the global Scientific
Visualizations page remains an additional overview.

- **Process Designer / Process Analysis:** The active saved scenario now loads
  its persisted engineering runs and shows a technology-specific 3D
  arrangement, an integrated schematic PFD, recorded gas composition and
  operating conditions, and CO₂ inlet/captured/outlet and capture-performance
  visuals. Configuration inputs, equipment-sizing inputs/results, and
  adsorption/regeneration cycle totals are shown when recorded. Cycle
  time-series, temperature/pressure profiles, and equipment duties are not
  inferred when the calculation does not provide them.
- **Technology Selection:** Registered technologies receive topology
  illustrations. The selected scenarios' compatible, ready calculation
  results can be compared by metric. The registry does not contain verified
  efficiency, energy, purity, cost, or operating-envelope data, so suitability
  is explicitly not assessed from catalog descriptions alone.
- **Energy & Utilities:** Persisted energy runs show reported electricity,
  thermal energy, heating, and cooling values and their units. An actual
  Sankey balance is unavailable because the current calculation does not
  report compatible entering, recovered, consumed, and lost energy streams.
- **Economic Analysis:** Ready TEA runs show currency-consistent equipment
  purchase-cost inputs, OPEX categories, and calculated annualized and
  per-tonne metrics. A cumulative cash-flow screening curve is derived only
  when installed CAPEX, an integer project lifetime, and explicit
  currency-matched annual cash flow are recorded; it follows the backend's
  constant annual/end-of-year assumption and is not a forecast. Unavailable
  cost-per-tonne-avoided values are not fabricated.
- **Environmental Analysis:** Ready carbon runs show captured, residual,
  recovered/utilized, avoided, and source-category emissions. Baseline versus
  post-capture comparison requires an explicit compatible baseline and the
  calculation's reported emissions.
- **Sensitivity and Scenario Comparison:** Ready low/baseline/high sensitivity
  TEA values and comparable Phase 3 scenario metrics are charted only when
  values and units are present and compatible. Other run inputs and trace data
  remain inspectable.

All module charts are sourced from the selected scenario's persisted
calculations or explicitly recorded inputs. Missing values are labeled
unavailable; schematic equipment geometry is labeled illustrative and is not
a validated design.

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
- Process-flow animation is opt-in and can be paused. 3D flow indicators show
  direction only and do not represent a calculated stream rate.
- Scene animation frames, resize observers, OrbitControls listeners, renderer,
  mesh/line geometries, materials, and label textures are disposed when the scene
  unmounts. Opening Presentation Mode unmounts the active workspace scene so
  it does not continue rendering underneath the overlay.
- Scenario Comparison plots only compatible, ready results shared by every
  selected scenario with the same known unit. The active scenario is highlighted.
- Process Designer loads the persisted engineering runs for saved scenarios;
  Phase 3 pages scope charts to the selected scenario. Technology comparisons
  use only selected scenarios with compatible, ready calculation values.
- The process view is not a validated simulation. The chart module currently
  displays persisted scalar outputs only; experimental isotherms, kinetics,
  breakthrough curves, and profiles remain unavailable without compatible
  source data.
- An authenticated local browser session was used to inspect the rendered 3D
  process scene and PFD against an existing scenario. The selected scenario
  lacked a process configuration and ready process values, so the interface
  correctly labeled the equipment as illustrative and the unavailable stream
  values as unavailable. No scenario data was changed.
- The authentication failure reported for Presentation Mode was traced to
  protected scenario/calculation loads and the API's missing/invalid-session
  response. The client already included session cookies; the prior UI retained
  a stale authenticated shell after a protected 401. The client now clears
  user/project context and prompts for sign-in. The historical request itself
  was not reproduced as part of this visualization update.

## Validation commands

Start the complete local application from the repository root in PowerShell.
The launcher verifies both services and the proxied API before reporting
readiness:

```powershell
.\start-carbonwise.ps1
```

Open `http://127.0.0.1:5175`, sign in, and select **Scientific Visualizations**
in the existing sidebar.

Run validation from `frontend/`:

```powershell
npm test
npm run build
```

The frontend tests cover API behavior, project storage, numeric-result
display rules, technology-specific equipment selection, and scenario-chart
unit compatibility. No backend code or database schema was changed for this
visualization work.

## Verification record

For this implementation:

- Frontend tests: **30 passed, 0 failed**.
- TypeScript check and Vite production build: **passed** (51 modules
  transformed). The lazy Three.js scene chunk is 530.44 kB minified
  (133.75 kB gzip), above Vite's 500 kB advisory threshold; it remains lazy
  loaded.
- The current browser check reached the sign-in page because no authenticated
  session was available; module-level signed-in runtime rendering could not be
  repeated in this session. A prior authenticated check verified the global
  scenario-specific 3D process scene and PFD, but not the new Phase 3 module
  charts.
- No backend code or database schema was changed for this visualization work.
