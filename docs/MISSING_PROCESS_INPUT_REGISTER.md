# Missing Process Input Register

## Initial state

The process registry contains category labels only. No plant measurements, literature reference cases, material-property defaults, operating setpoints, costs, or emissions benchmarks are seeded. Values must be supplied by a project user with their original units and provenance.

## Scenario completeness fields

The saved validation report tracks the following as missing when not supplied:

- emission source;
- gas stream or literature reference case;
- CO2, N2, O2, H2O, SOx, NOx, and particulate composition values;
- gas flow rate and its reference temperature/pressure;
- operating temperature and total pressure;
- wet/dry basis and humidity;
- process configuration;
- material record.

CO2 partial pressure is stored separately when supplied. It is not calculated from composition and total pressure. An unspecified capture technology is prevented by the scenario request schema; capture-material availability is not considered scientific approval.

## Warnings and follow-up

The application also reports missing original units, unknown composition basis, unverified literature parameters, and pressure values that cannot safely be compared. Dataset-import warnings retain the source file/version/row lineage.

This register is a workflow aid, not a declaration that these fields are sufficient for engineering design. Qualified engineers must define the applicable process boundary and additional measurements before any process calculation is introduced.

## Master Prompt 5 updates

The Gibson 2015 literature case supplies source-inspected TGA and cyclic laboratory conditions, sorbent properties, and adsorption heats. It does not populate industrial source, wet/dry plant composition, gas flow, plant pressure, humidity, regeneration duty, pressure drop, adsorbent inventory, or economic inputs. Industrial flue-gas and cost fields therefore remain missing and blocked.

## Master Prompt 8 updates

Additional blocking inputs:

- Predictive target definition, source-verification approval, target comparability review, DOI coverage, frozen features, and leakage review.
- Comparable adsorbent adsorption and regeneration capacities, matching units and conditions, cyclic evidence, regeneration performance, stability, uncertainty, and reviewer-approved sources.
- A validated executable process model, approved objective, verified lower/upper bounds, constraints, validation domain, and approved scientific review.
- CAPEX categories, annual OPEX categories, energy and material prices, equipment specifications, cost year, geography, currency, lifecycle, discount rate, throughput, and source metadata.
- Explicit OAT perturbations or Monte Carlo distributions with source and uncertainty classification.
