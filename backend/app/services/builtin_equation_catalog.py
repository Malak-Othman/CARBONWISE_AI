from typing import Any

from sqlalchemy.orm import Session

from backend.app.services.engineering_equation_catalog import import_equation_catalog


SOURCES: list[dict[str, Any]] = [
    {
        "source_id": "OPENSTAX-CHEMISTRY-2E",
        "title": "Chemistry 2e",
        "authors": "Paul Flowers; Klaus Theopold; Richard Langley; William R. Robinson",
        "publication_year": 2019,
        "publisher": "OpenStax, Rice University",
        "doi": None,
        "url": "https://openstax.org/books/chemistry-2e/pages/9-2-relating-pressure-volume-amount-and-temperature-the-ideal-gas-law",
        "license": "CC BY-NC-SA 4.0",
        "retrieval_status": "SOURCE_RETRIEVED_AND_INSPECTED",
        "retrieved_and_inspected": True,
    },
    {
        "source_id": "BOZONC-ET-AL-2024-HFMC",
        "title": "3D-CFD Modeling of Hollow-Fiber Membrane Contactor for CO2 Absorption Using MEA Solution",
        "authors": "Alexandru-Constantin Bozonc; Vlad-Cristian Sandu; Calin-Cristian Cormos; Ana-Maria Cormos",
        "publication_year": 2024,
        "publisher": "MDPI, Membranes, 14(4), Article 86",
        "doi": "10.3390/membranes14040086",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11052018/",
        "license": "CC BY 4.0",
        "retrieval_status": "SOURCE_RETRIEVED_AND_INSPECTED",
        "retrieved_and_inspected": True,
    },
]

EQUATIONS: list[dict[str, Any]] = [
    {
        "equation_id": "EQ-GAS-IDEAL-001",
        "domain": "Thermodynamics and physical properties",
        "subdomain": "Ideal-gas reference-state flow conversion",
        "name": "Ideal gas law",
        "formula": "P V = n R T",
        "formula_notation": "For a steady volumetric flow at an explicitly declared reference state: n_dot = V_dot P_ref / (R T_ref).",
        "variables": [
            {"symbol": "P", "definition": "Absolute gas pressure", "unit": "Pa"},
            {"symbol": "V", "definition": "Gas volume", "unit": "m3"},
            {"symbol": "n", "definition": "Amount of substance", "unit": "kmol"},
            {"symbol": "R", "definition": "Universal gas constant", "unit": "Pa m3/(kmol K)"},
            {"symbol": "T", "definition": "Absolute temperature", "unit": "K"},
            {"symbol": "P_ref", "definition": "Absolute reference pressure for the reported gas volume", "unit": "Pa(a)"},
            {"symbol": "V_dot", "definition": "Volumetric flow at the declared reference state", "unit": "m3/s"},
            {"symbol": "n_dot", "definition": "Molar flow at the declared reference state", "unit": "kmol/s"},
        ],
        "required_inputs": [
            {"name": "volumetric_flow_at_reference_state", "unit": "m3/s"},
            {"name": "absolute_reference_pressure", "unit": "Pa(a)"},
            {"name": "absolute_reference_temperature", "unit": "K"},
        ],
        "calculated_outputs": [
            {"name": "total_molar_flow", "unit": "kmol/s"},
        ],
        "engineering_purpose": "Convert a gas volumetric flow reported at a specified reference temperature and absolute pressure to total molar flow. Component distribution is a separate mole-fraction calculation and is not attributed to this source record.",
        "applicable_technology": ["technology-independent gas-stream basis calculation"],
        "workflow_stages": [
            "3. Project Engineering Design Basis",
            "4. Flue-gas characterization and thermodynamic properties",
            "9. Overall and component mass balances",
        ],
        "assumptions": [
            "Gas is treated as ideal at the explicitly supplied reference state.",
            "Pressure is absolute, not gauge.",
            "Temperature is absolute.",
            "The volumetric flow and reference state use the same wet/dry composition basis.",
        ],
        "validity_range": {
            "source_statement": "OpenStax states ideal behavior is reasonable at relatively low pressure and high temperature and is less reasonable at relatively high pressure and low temperature.",
            "numerical_bounds": "No numerical pressure or temperature validity thresholds are given in the cited section.",
        },
        "limitations": [
            "Use a validated real-gas equation of state when ideal behavior is not justified; no such EOS is implied by this record.",
            "A normal or standard-volume label is insufficient by itself; reference temperature and absolute pressure must be explicit.",
            "Mixture mass flow is not calculated unless component molecular weights are also supplied.",
            "The component-flow multiplication in the current calculation is a separate relation and has not yet been registered against an inspected source.",
        ],
        "implementation_path": "backend/app/services/engineering.py",
        "implementation_function": "calculate_molar_balance",
        "validation_status": [
            "SOURCE_VERIFIED",
            "IMPLEMENTED",
            "UNIT_TESTED",
            "INDEPENDENTLY_VALIDATED",
            "REGISTERED",
            "FRONTEND_VISIBLE",
        ],
        "evidence": [
            {
                "type": "source_example_recalculation",
                "reference": "Example 9.9",
                "result": "Using the source's rounded 1.02e3 L, 0.980 atm, and 298 K gives approximately 40.9 mol; the textbook reports 40.8 mol from 655 g CH4 and rounds the calculated volume to 1.02e3 L.",
                "comparison": "Agreement within the rounding precision of the published example; this is a basic equation check, not validation of a non-ideal or CCUS process model.",
            }
        ],
        "version": "1.0.0",
        "sources": [
            {
                "source_id": "OPENSTAX-CHEMISTRY-2E",
                "source_location": "Section 9.2, heading 'The Ideal Gas Law'; Example 9.9. No formal equation number is printed.",
                "source_verification_status": "SOURCE_VERIFIED",
                "independent_validation_status": "INDEPENDENTLY_VALIDATED",
                "benchmark_reference": {
                    "source_example": "Example 9.9, methane: 655 g CH4, 25 C, 745 torr; source rounds amount to 40.8 mol and volume to 1.02e3 L.",
                    "recalculated_from_rounded_values": "PV/(RT) = (0.980 atm)(1.02e3 L)/((0.08206 L atm mol-1 K-1)(298 K)) ~= 40.9 mol.",
                    "implementation_test": "test_molar_balance_matches_openstax_ideal_gas_example",
                    "interpretation": "The small difference is consistent with the source example's rounded volume and conditions.",
                },
            }
        ],
    },
    {
        "equation_id": "EQ-HFMC-CONTINUITY-001",
        "domain": "Material and component balances",
        "subdomain": "Transient fluid-phase continuity",
        "name": "Transient mass continuity equation",
        "formula": "∂ρ_i/∂t + ∇·(ρ_i u_i) = 0",
        "formula_notation": "For each modeled phase i, local density accumulation plus divergence of convective mass flux is zero.",
        "variables": [
            {"symbol": "ρ_i", "definition": "Density field of phase i", "unit": "kg/m3"},
            {"symbol": "t", "definition": "Time", "unit": "s"},
            {"symbol": "u_i", "definition": "Velocity field of phase i", "unit": "m/s"},
            {"symbol": "∇", "definition": "Spatial gradient/divergence operator", "unit": "1/m"},
        ],
        "required_inputs": [
            {"name": "phase_density_field", "unit": "kg/m3"},
            {"name": "phase_velocity_field", "unit": "m/s"},
            {"name": "time_and_spatial_discretization", "unit": "s and m"},
        ],
        "calculated_outputs": [
            {"name": "local_mass_conservation_residual", "unit": "kg/(m3 s)"},
        ],
        "engineering_purpose": "Enforce transient local mass conservation for each phase in the cited hollow-fiber membrane contactor CFD model.",
        "applicable_technology": ["aqueous-MEA absorption in a hollow-fiber membrane contactor"],
        "workflow_stages": [
            "8. Capture-process engineering calculations",
            "9. Overall and component mass balances",
            "11. Heat and mass transfer",
        ],
        "assumptions": [
            "The cited model applies the continuity equation to gas and liquid phases.",
            "The source model assumes isothermal fluid operation, non-wetted membranes, Henry-law CO2 solubility in aqueous MEA, and fully developed laminar flow in both phases.",
        ],
        "validity_range": {
            "source_geometry": "Three-dimensional hollow-fiber membrane contactor CFD model.",
            "source_operating_example": "Gas flow 1-3 L/min, liquid flow 10-30 L/h, 10 vol% CO2, 5 wt% MEA, 298 K, 1 bar; these are the cited study's simulation conditions, not universal correlation limits.",
            "numerical_bounds": "No generic calibration range is claimed for this conservation equation.",
        },
        "limitations": [
            "CARBONWISE does not currently implement a transient spatial CFD solver for this model.",
            "This equation is not the selective solution-diffusion membrane equation and does not alone calculate CO2 capture, membrane area, or pressure drop.",
            "The study's model is specifically an aqueous-MEA hollow-fiber membrane contactor and must not be generalized to DEA, MDEA, or standalone gas-separation membranes.",
        ],
        "implementation_path": "Not implemented; source-verified reference only.",
        "implementation_function": "none",
        "validation_status": [
            "SOURCE_VERIFIED",
            "REGISTERED",
            "FRONTEND_VISIBLE",
            "BLOCKED",
        ],
        "evidence": [
            {
                "type": "source_equation_inspection",
                "result": "Equation (1) is printed in the article's Section 2.1, 'Continuity Equation', and the text identifies it as the gas- and liquid-phase continuity equations solved in dynamic conditions.",
                "independent_validation": "No implementation or independent CFD benchmark check was performed; execution is blocked by the absence of a spatial transient solver.",
            }
        ],
        "version": "1.0.0",
        "sources": [
            {
                "source_id": "BOZONC-ET-AL-2024-HFMC",
                "source_location": "Section 2, 'Mathematical Model Approach'; Section 2.1, 'Continuity Equation'; Equation (1).",
                "source_verification_status": "SOURCE_VERIFIED",
                "independent_validation_status": "BLOCKED",
                "benchmark_reference": {
                    "equation_number": "(1)",
                    "source_context": "Transient CFD continuity for each gas/liquid phase in an aqueous-MEA hollow-fiber membrane contactor.",
                    "reason_not_independently_validated": "The source's CFD model is not implemented in CARBONWISE, so there is no corresponding calculation to compare.",
                },
            }
        ],
    },
    {
        "equation_id": "EQ-HFMC-SPECIES-TRANSPORT-001",
        "domain": "Heat and mass transfer",
        "subdomain": "Reactive liquid-phase convection-diffusion in an HFMC",
        "name": "Shell-side species transport balance with reaction",
        "formula": "∂c_j/∂t + ∇·(-D_{j,L} ∇c_j) + u·∇c_j = R_j",
        "formula_notation": "Transient accumulation plus diffusive-flux divergence plus convection equals the species reaction source in the liquid shell compartment.",
        "variables": [
            {"symbol": "c_j", "definition": "Liquid-phase concentration of species j", "unit": "mol/m3"},
            {"symbol": "t", "definition": "Time", "unit": "s"},
            {"symbol": "D_{j,L}", "definition": "Liquid-phase diffusion coefficient of species j", "unit": "m2/s"},
            {"symbol": "u", "definition": "Liquid-phase velocity field", "unit": "m/s"},
            {"symbol": "R_j", "definition": "Volumetric production rate of species j by reaction", "unit": "mol/(m3 s)"},
            {"symbol": "∇", "definition": "Spatial gradient/divergence operator", "unit": "1/m"},
        ],
        "required_inputs": [
            {"name": "liquid_species_concentration_field", "unit": "mol/m3"},
            {"name": "liquid_velocity_field", "unit": "m/s"},
            {"name": "liquid_diffusion_coefficient", "unit": "m2/s"},
            {"name": "species_reaction_rate_field", "unit": "mol/(m3 s)"},
            {"name": "time_and_spatial_discretization", "unit": "s and m"},
        ],
        "calculated_outputs": [
            {"name": "local_species_balance_residual", "unit": "mol/(m3 s)"},
        ],
        "engineering_purpose": "Describe transient liquid-shell species transport by diffusion and convection with a reaction source in the cited aqueous-MEA hollow-fiber membrane-contactor model.",
        "applicable_technology": ["aqueous-MEA absorption in a hollow-fiber membrane contactor"],
        "workflow_stages": [
            "8. Capture-process engineering calculations",
            "9. Overall and component mass balances",
            "11. Heat and mass transfer",
        ],
        "assumptions": [
            "The equation is applied to species in the liquid shell compartment of the cited HFMC model.",
            "The source model assumes isothermal operation, non-wetted membranes, and fully developed laminar flow.",
        ],
        "validity_range": {
            "source_geometry": "Three-dimensional hollow-fiber membrane contactor with aqueous MEA in the shell compartment.",
            "source_operating_example": "The paper studies 5 wt% MEA at 298 K and 1 bar, with gas flow 1-3 L/min and liquid flow 10-30 L/h; these are study conditions, not universal correlation limits.",
            "numerical_bounds": "No generic calibration range is claimed for this species conservation equation.",
        },
        "limitations": [
            "CARBONWISE does not implement the spatial transient solver required to execute this equation.",
            "The reaction source term requires a separately qualified species reaction model and parameters.",
            "This is not a standalone gas-separation membrane model and must not be generalized to other solvents or contactor geometries.",
        ],
        "implementation_path": "Not implemented; source-verified reference only.",
        "implementation_function": "none",
        "validation_status": [
            "SOURCE_VERIFIED",
            "REGISTERED",
            "FRONTEND_VISIBLE",
            "BLOCKED",
        ],
        "evidence": [
            {
                "type": "source_equation_inspection",
                "result": "Equation (9) is printed in Section 2.5, 'Species Transport—Shell'; the surrounding text identifies diffusion, convection, and the chemical reaction rate in the liquid shell.",
                "independent_validation": "No corresponding CARBONWISE solver or independently checked source benchmark is available; execution is blocked.",
            }
        ],
        "version": "1.0.0",
        "sources": [
            {
                "source_id": "BOZONC-ET-AL-2024-HFMC",
                "source_location": "Section 2.5, 'Species Transport—Shell'; Equation (9).",
                "source_verification_status": "SOURCE_VERIFIED",
                "independent_validation_status": "BLOCKED",
                "benchmark_reference": {
                    "equation_number": "(9)",
                    "source_context": "Transient reactive species transport in the liquid shell of an aqueous-MEA hollow-fiber membrane contactor.",
                    "reason_not_independently_validated": "The spatial transient solver and the source-specific reaction-rate model are not implemented in CARBONWISE.",
                },
            }
        ],
    },
    {
        "equation_id": "EQ-HFMC-REMOVAL-EFFICIENCY-001",
        "domain": "Material and component balances",
        "subdomain": "HFMC concentration-removal efficiency",
        "name": "HFMC CO2 concentration-removal efficiency",
        "formula": "η_CO2 = (1 - C_CO2,outlet / C_CO2,inlet) × 100%",
        "formula_notation": "The paper defines concentration removal as the percentage decrease in CO2 concentration between the flue-gas inlet and clean-gas outlet.",
        "variables": [
            {"symbol": "η_CO2", "definition": "CO2 concentration-removal efficiency", "unit": "%"},
            {"symbol": "C_CO2,inlet", "definition": "CO2 concentration in the flue gas entering the HFMC", "unit": "same concentration unit and basis as outlet"},
            {"symbol": "C_CO2,outlet", "definition": "CO2 concentration in the clean gas leaving the HFMC", "unit": "same concentration unit and basis as inlet"},
        ],
        "required_inputs": [
            {"name": "inlet_co2_concentration", "unit": "consistent concentration unit and basis"},
            {"name": "outlet_co2_concentration", "unit": "same concentration unit and basis as inlet"},
        ],
        "calculated_outputs": [
            {"name": "co2_concentration_removal_efficiency", "unit": "%"},
        ],
        "engineering_purpose": "Report the concentration-removal metric used to compare inlet and outlet CO2 concentrations in the cited HFMC study.",
        "applicable_technology": ["aqueous-MEA absorption in a hollow-fiber membrane contactor"],
        "workflow_stages": [
            "8. Capture-process engineering calculations",
            "9. Overall and component mass balances",
            "20. Scenario comparison and engineering recommendation",
        ],
        "assumptions": [
            "Inlet and outlet concentrations use a consistent concentration unit, measurement basis, and reporting convention.",
            "The output is the paper's concentration-removal metric, not a component molar-flow balance.",
        ],
        "validity_range": {
            "source_geometry": "The cited aqueous-MEA hollow-fiber membrane-contactor model and its experimental comparison.",
            "source_operating_example": "The paper's validation includes 5 wt% MEA, 298 K, 1 bar, gas flow 1-3 L/min, liquid flow 10-30 L/h, and inlet CO2 fractions from 0.10 to 0.16; these are study conditions, not universal limits.",
            "numerical_bounds": "No general operating range is established for applying this concentration metric to other process configurations.",
        },
        "limitations": [
            "This concentration ratio does not by itself calculate captured CO2 mass or molar flow; those require inlet and outlet component-flow balances.",
            "It is not interchangeable with CO2 recovery, product purity, or avoided emissions.",
            "The HFMC performance model producing these concentrations is not implemented in CARBONWISE.",
        ],
        "implementation_path": "Not implemented as an HFMC model output; source-verified metric only.",
        "implementation_function": "none",
        "validation_status": [
            "SOURCE_VERIFIED",
            "REGISTERED",
            "FRONTEND_VISIBLE",
            "BLOCKED",
        ],
        "evidence": [
            {
                "type": "source_equation_inspection",
                "result": "Equation (14) is printed in the article as the CO2 capture-rate percentage based on inlet and outlet flue-gas concentrations. It is catalogued as concentration-removal efficiency to avoid conflating it with mass capture rate.",
                "independent_validation": "The paper reports comparison of its HFMC model with experimental data, but CARBONWISE does not implement that model and no independent reproduction was performed.",
            }
        ],
        "version": "1.0.0",
        "sources": [
            {
                "source_id": "BOZONC-ET-AL-2024-HFMC",
                "source_location": "Section 2.5, 'Species Transport—Shell'; Equation (14); model-validation discussion in Section 3.1.",
                "source_verification_status": "SOURCE_VERIFIED",
                "independent_validation_status": "BLOCKED",
                "benchmark_reference": {
                    "equation_number": "(14)",
                    "source_context": "Concentration-based CO2 removal percentage for aqueous-MEA HFMC simulations compared with experimental data.",
                    "reason_not_independently_validated": "The underlying HFMC model and source validation dataset have not been independently reproduced in CARBONWISE.",
                },
            }
        ],
    },
]


def register_builtin_equation_catalog(session: Session) -> dict[str, int]:
    return import_equation_catalog(session, SOURCES, EQUATIONS)
