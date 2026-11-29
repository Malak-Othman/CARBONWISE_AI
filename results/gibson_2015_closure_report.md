# Gibson 2015 DOI audit closure

DOI: `10.1016/j.micromeso.2015.01.044`

## Closure decision

**Administrative closure: YES. Scientific approval: NO.** The final disposition file assigns one status to each of the 13 dataset records. The DOI audit can be closed for the current project workflow with its scientific limitations recorded. All 13 records remain excluded from modeling pending evidence resolution; no dataset, model, approval gate, or training status is changed by this closure.

The disposition counts are 8 `VERIFIED_WITH_QUALIFICATION`, 5 `UNRESOLVED`, and 0 `VERIFIED`. Here, qualified verification means that a source Table 5 capacity/formulation mapping is supported, while one or more material/protocol limitations remain; it does not mean the dataset's 600-minute duration or equilibrium status is verified.

## What is verified

- The manuscript's Table 5 (printed p. 23) reports capacities in mmol g⁻¹ after 5 hours at 75 °C. Its reported values and loading series match all 13 assigned dataset values when loading, nitrogen content, and available support descriptors are considered together. The detailed row-by-row decisions and limitations are in [gibson_2015_final_disposition.csv](./gibson_2015_final_disposition.csv).
- Section 2.4 (p. 7) describes TGA uptake measurement, a 0.1 bar CO₂ partial pressure, and the 50 cm³/min He stabilization flow followed by 5 cm³/min CO₂ + 45 cm³/min He.
- Sections 2.1–2.2 (pp. 5–6) identify micro-AC, meso-AC, TETA, and branched PEI600, and describe amine loading relative to dried carbon. Table 1 (p. 21) distinguishes the two support types.
- The source describes a dry gas stream in section 3.3 (p. 15). It does not report a numeric RH.
- The repeated meso-AC-TETA(50) run in Table 5 (p. 23) is 1.33 mmol g⁻¹. It is not one of the 13 dataset records and was not added to any dataset.

## Final record dispositions and future training

The current eligibility decision is `EXCLUDED_PENDING_EVIDENCE` for every record:

- **Rows 1215–1218 and 1219–1222 (TETA):** source capacity/formulation mappings are qualified, not unconditionally verified. The source says 5 h (300 min), while dataset `ads_time` is 600 min. Dataset support is only `AC`; micro-AC versus meso-AC is inferred from BET/pore descriptors rather than directly recorded. Do not treat the current 600-minute feature as source-verified. These records may be reconsidered for future training only after the duration/feature discrepancy is resolved and the target is explicitly treated as a 5-hour finite-time capacity—not as equilibrium unless independently established. Row 1217 (micro-AC-TETA(50)) is explicitly not at equilibrium after 5 h (section 3.3, p. 14). Row 1218 is Table 5's 65% formulation, while the discussion names 75% in its non-equilibrium statement; do not transfer that statement to the 65% row.
- **Rows 1223–1227 (PEI series):** disposition is `UNRESOLVED`. Capacities/loading map to Table 5, but dataset `BPEI`, MW 350 conflicts with source branched `PEI600`, MW 600. Do not silently normalize the identity. Future training consideration requires resolving that material identity and the 600-versus-300-minute discrepancy.
- **Equilibrium:** the paper provides a 5-hour finite-time measurement. It explicitly identifies micro-AC-TETA(50) as not having reached equilibrium in that time. For the other specific formulations, equilibrium is not established by the available source text. Do not relabel any record as an equilibrium capacity.

## Unresolved scientific and data issues

1. **Duration mismatch across all 13 records:** dataset value 600 min versus Table 5's 5 hours (300 min). The capacity value may map to Table 5, but the dataset duration is not verified.
2. **PEI identity conflict, rows 1223–1227:** dataset BPEI/MW 350 versus source branched PEI600/MW 600.
3. **Support identity is indirect:** dataset records say `AC`; micro-/meso-AC assignments rely on matching BET/pore-volume descriptors, not a row-level material name in the dataset.
4. **Equilibrium status:** row 1217 is explicitly non-equilibrium at 5 hours. For rows 1215–1216 and 1218–1227, a formulation-specific equilibrium assertion is not established. The 65%/75% inconsistency for row 1218 remains unresolved.
5. **Unmatched source repeat:** Table 5's meso-AC-TETA(50), run 2 at 1.33 mmol g⁻¹ has no corresponding dataset row; it remains source-only.
6. **Pressure:** source reports 0.1 bar CO₂ partial pressure; Figure 8 (p. 30) gives 0.1 bar CO₂ + 0.9 bar He but does not state total pressure. Equivalence to the dataset's 10 vol% cannot be asserted without that total-pressure statement.
7. **Humidity:** a dry gas stream is described, but exact RH is not reported.
8. **Pore diameter:** exact dataset pore-diameter values are not directly matched to Table 1; the source gives pore ranges/mean descriptors.

## Scope and integrity

This closure adds only the final disposition CSV and this report. The existing [record-level audit](./gibson_2015_record_level_audit.csv), [primary-source verification](./primary_source_verification.csv), and [target comparability summary](./target_comparability_summary.csv) remain unchanged. The protected [modeling dataset](../data/processed/modeling_dataset.csv) remains unchanged with SHA-256 `373F16F76FADD1E83FCABDDA673D9CC5EA751147047AF3E3EC60B9EE100FE50B`. No raw/processed data, model/training files, feature definitions, endpoints, approval gates, or other DOI records were changed.
