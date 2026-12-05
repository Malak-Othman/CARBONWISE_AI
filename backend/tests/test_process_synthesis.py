from backend.app.services.process_synthesis import _technology_units


def test_mea_synthesis_uses_technology_specific_unit_operations():
    units, limitations = _technology_units("MEA-IECM-2019-1", "chemical_absorption")

    tags = {unit["tag"] for unit in units}
    assert {"C-101", "V-101", "V-102", "E-101", "P-101", "C-102"} == tags
    assert any("sizing" in item.lower() for item in limitations)


def test_psa_synthesis_uses_bed_and_pressure_handling_units():
    units, limitations = _technology_units("PSA-IECM-2017-1", "psa")

    types = {unit["type"] for unit in units}
    assert "adsorption_bed" in types
    assert "blower_or_compressor" in types
    assert any("Bed count" in item for item in limitations)


def test_unsupported_synthesis_does_not_invent_a_topology():
    units, limitations = _technology_units("UNKNOWN-1", "unknown")

    assert units == []
    assert limitations == [
        "No source-supported unit-operation topology is registered for this model."
    ]
