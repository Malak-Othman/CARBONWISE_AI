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
