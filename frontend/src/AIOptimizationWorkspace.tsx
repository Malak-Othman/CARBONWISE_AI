import { useEffect, useState, type FormEvent } from "react";
import {
  createMP8Adsorbent,
  createMP8DecisionReport,
  getApiErrorMessage,
  getMP8MlStatus,
  listMP8Adsorbents,
  listMP8DecisionReports,
  listMP8Optimizations,
  listMP8Uncertainty,
  rankMP8Adsorbents,
  runMP8Optimization,
  runMP8Uncertainty,
  runMP3TEA,
  listMP3TEA,
  runMP3Carbon,
  listMP3Carbon,
  getMLDatasetValidation,
  getPhase5MlStatus,
  requestPrediction,
  runPareto,
  listMLDatasetApprovals,
  requestMLDatasetApproval,
  listMLTrainingRuns,
  runMLTraining,
  type MP8AdsorbentCandidate,
  type MP8DecisionReport,
  type MP8OptimizationRun,
  type MP8UncertaintyRun,
  type Project,
  type MLDatasetValidation,
  type MLDatasetApproval,
  type MLTrainingRun,
  type MP3TEARun,
  type MP3CarbonRun,
} from "./api";

type Tab = "models" | "adsorbents" | "optimization" | "tea" | "uncertainty" | "scenarios" | "decision";

const tabs: { id: Tab; label: string }[] = [
  { id: "models", label: "Model and Evidence Center" },
  { id: "adsorbents", label: "Adsorbent Intelligence" },
  { id: "optimization", label: "Process Optimization" },
  { id: "tea", label: "Techno-Economic Analysis" },
  { id: "uncertainty", label: "Sensitivity & Uncertainty" },
  { id: "scenarios", label: "Scenario Comparison" },
  { id: "decision", label: "Decision Intelligence" },
];

export default function AIOptimizationWorkspace({
  projects,
  selectedProjectId,
  onSelectProject,
  activeScenarioId,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  activeScenarioId: string | null;
}) {
  const [tab, setTab] = useState<Tab>("models");
  const [status, setStatus] = useState<Record<string, unknown> | null>(null);
  const [adsorbents, setAdsorbents] = useState<MP8AdsorbentCandidate[]>([]);
  const [optimizations, setOptimizations] = useState<MP8OptimizationRun[]>([]);
  const [uncertainty, setUncertainty] = useState<MP8UncertaintyRun[]>([]);
  const [reports, setReports] = useState<MP8DecisionReport[]>([]);
  const [mlValidation, setMLValidation] = useState<MLDatasetValidation | null>(null);
  const [mlApprovals, setMLApprovals] = useState<MLDatasetApproval[]>([]);
  const [mlRuns, setMLRuns] = useState<MLTrainingRun[]>([]);
  const [teaRuns, setTEARuns] = useState<MP3TEARun[]>([]);
  const [carbonRuns, setCarbonRuns] = useState<MP3CarbonRun[]>([]);
  const [phase5Status, setPhase5Status] = useState<Record<string, unknown> | null>(null);
  const [predictionInputs, setPredictionInputs] = useState<Record<string, string>>({
    support: "",
    amine1: "",
    organic_pct: "",
    bet: "",
    pore_vol: "",
    pore_diam: "",
    temp_c: "",
    co2_vol: "",
    rh: "",
  });
  const [predictionResult, setPredictionResult] = useState<Record<string, unknown> | null>(null);
  const [paretoJson, setParetoJson] = useState("{}");
  const [paretoResult, setParetoResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [adsorbentName, setAdsorbentName] = useState("");
  const [amine, setAmine] = useState("");
  const [support, setSupport] = useState("");
  const [propertiesJson, setPropertiesJson] = useState("{}");
  const [evidenceJson, setEvidenceJson] = useState("{}");
  const [rankJson, setRankJson] = useState("{\"working_capacity\":0.30,\"adsorption\":0.25,\"regeneration\":0.20,\"evidence\":0.15,\"completeness\":0.10}");
  const [optimizationJson, setOptimizationJson] = useState("{\"objective\":\"maximize_co2_capture\",\"decision_variables\":{\"co2_capture_fraction\":{\"lower\":0.85,\"upper\":0.95,\"initial\":0.90}},\"constraints\":[{\"variable\":\"co2_capture_fraction\",\"operator\":\"le\",\"value\":0.95},{\"variable\":\"co2_capture_fraction\",\"operator\":\"ge\",\"value\":0.85}],\"scientific_approval\":{\"validated_process_model\":true,\"approved_objective\":true,\"verified_decision_bounds\":true,\"approved_constraints\":true,\"validation_domain\":\"Preliminary Cement Benchmark TSA capture fraction screening\"}}");
  const [uncertaintyJson, setUncertaintyJson] = useState("{}");
  const [reportTitle, setReportTitle] = useState("");
  const [reportJson, setReportJson] = useState("{}");
  const [teaJson, setTeaJson] = useState("{}");
  const [carbonJson, setCarbonJson] = useState("{}");

  useEffect(() => {
    if (projects.length === 0) return;
    if (!selectedProjectId || !projects.some((item) => item.id === selectedProjectId)) {
      onSelectProject(projects[0].id);
    }
  }, [projects, selectedProjectId, onSelectProject]);

  useEffect(() => {
    let active = true;
    getMP8MlStatus().then((value) => active && setStatus(value)).catch((item) => active && setError(getApiErrorMessage(item)));
    getMLDatasetValidation().then((value) => active && setMLValidation(value)).catch((item) => active && setError(getApiErrorMessage(item)));
    getPhase5MlStatus().then((value) => active && setPhase5Status(value)).catch((item) => active && setError(getApiErrorMessage(item)));
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!selectedProjectId) {
      setAdsorbents([]);
      setOptimizations([]);
      setUncertainty([]);
      setReports([]);
      setTEARuns([]);
      setCarbonRuns([]);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      listMP8Adsorbents(selectedProjectId),
      listMP8Optimizations(selectedProjectId),
      listMP8Uncertainty(selectedProjectId),
      listMP8DecisionReports(selectedProjectId),
      listMLDatasetApprovals(selectedProjectId),
      listMLTrainingRuns(selectedProjectId),
      listMP3TEA(selectedProjectId),
      listMP3Carbon(selectedProjectId),
    ]).then(([a, o, u, r, approvals, runs, tea, carbon]) => {
      if (!active) return;
      setAdsorbents(a);
      setOptimizations(o);
      setUncertainty(u);
      setReports(r);
      setMLApprovals(approvals);
      setMLRuns(runs);
      setTEARuns(tea);
      setCarbonRuns(carbon);
    }).catch((item) => active && setError(getApiErrorMessage(item))).finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [selectedProjectId]);

  function parseJson(value: string): Record<string, unknown> {
    const parsed = JSON.parse(value);
    if (parsed === null || Array.isArray(parsed) || typeof parsed !== "object") throw new Error("JSON must be an object.");
    return parsed;
  }

  async function addAdsorbent(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    try {
      await createMP8Adsorbent(selectedProjectId, {
        name: adsorbentName,
        amine: amine || null,
        support: support || null,
        properties: parseJson(propertiesJson),
        evidence: parseJson(evidenceJson),
      });
      setAdsorbents(await listMP8Adsorbents(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function rankAdsorbents(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    try {
      const weights = parseJson(rankJson);
      await rankMP8Adsorbents(selectedProjectId, adsorbents.map((item) => item.id), weights as Record<string, number>);
      setAdsorbents(await listMP8Adsorbents(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitOptimization(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    if (!activeScenarioId) {
      setError("Select a process scenario before running optimization.");
      return;
    }
    try {
      const payload = parseJson(optimizationJson);
      await runMP8Optimization(selectedProjectId, { scenario_id: activeScenarioId, ...payload });
      setOptimizations(await listMP8Optimizations(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitUncertainty(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    if (!activeScenarioId) {
      setError("Select a process scenario before running sensitivity or uncertainty.");
      return;
    }
    try {
      const payload = parseJson(uncertaintyJson);
      await runMP8Uncertainty(selectedProjectId, { scenario_id: activeScenarioId, ...payload });
      setUncertainty(await listMP8Uncertainty(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function requestApproval(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !mlValidation) return;
    try {
      await requestMLDatasetApproval(selectedProjectId, {
        dataset_sha256: mlValidation.dataset_sha256,
        target_definition: {
          name: "CO2 Capacity (mmol/g)",
          endpoint_status: "unresolved",
        },
        feature_manifest: {
          features: ["support", "amine1", "organic_pct", "bet", "pore_vol", "pore_diam", "temp_c", "co2_vol", "rh"],
          doi_usage: "grouping_only",
        },
        source_verification: {
          primary_sources_verified: false,
          target_endpoint_verified: false,
          target_unit_verified: false,
          conditions_comparable: false,
          cycle_conditions_separated: false,
        },
        unresolved_evidence: mlValidation.unresolved_evidence,
      });
      setMLApprovals(await listMLDatasetApprovals(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function startTraining(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !mlValidation) return;
    try {
      await runMLTraining(selectedProjectId, {
        dataset_identifier: mlValidation.dataset_identifier,
        dataset_sha256: mlValidation.dataset_sha256,
        features: ["support", "amine1", "organic_pct", "bet", "pore_vol", "pore_diam", "temp_c", "co2_vol", "rh"],
        random_seed: 42,
      });
      setMLRuns(await listMLTrainingRuns(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitExploratoryPrediction(event: FormEvent) {
    event.preventDefault();
    try {
      const featureInputs: Record<string, string | number | null> = {};
      const inputUnits: Record<string, string | null> = {};
      for (const [name, value] of Object.entries(predictionInputs)) {
        if (!value.trim()) {
          featureInputs[name] = null;
          continue;
        }
        if (["support", "amine1"].includes(name)) {
          featureInputs[name] = value.trim();
          inputUnits[name] = null;
        } else {
          const number = Number(value);
          if (!Number.isFinite(number)) throw new Error(`${name} must be numeric.`);
          featureInputs[name] = number;
          inputUnits[name] =
            name === "bet" ? "m2/g" :
            name === "pore_vol" ? "cm3/g" :
            name === "pore_diam" ? "nm" :
            name === "temp_c" ? "degC" :
            name === "co2_vol" ? "vol%" :
            name === "rh" || name === "organic_pct" ? "%" :
            null;
        }
      }
      setPredictionResult(await requestPrediction({
        project_id: selectedProjectId,
        model_id: null,
        feature_inputs: featureInputs,
        input_units: inputUnits,
      }));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitPareto(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    try {
      const payload = parseJson(paretoJson);
      setParetoResult(await runPareto(selectedProjectId, {
        ...payload,
        scenario_id: activeScenarioId,
      }));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitTEA(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    try {
      await runMP3TEA(selectedProjectId, { scenario_id: activeScenarioId, tea: parseJson(teaJson) });
      setTEARuns(await listMP3TEA(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitCarbon(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    try {
      await runMP3Carbon(selectedProjectId, { scenario_id: activeScenarioId, carbon_accounting: parseJson(carbonJson) });
      setCarbonRuns(await listMP3Carbon(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  async function submitReport(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    try {
      const payload = parseJson(reportJson);
      await createMP8DecisionReport(selectedProjectId, { title: reportTitle, ...payload });
      setReports(await listMP8DecisionReports(selectedProjectId));
      setError(null);
    } catch (item) {
      setError(getApiErrorMessage(item));
    }
  }

  return (
    <section className="mp8-page">
      <div className="mp8-toolbar">
        <label className="process-field">
          <span>Project</span>
          <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
            <option value="">Select project</option>
            {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
      </div>
      <div className="mp8-tabs" role="tablist">
        {tabs.map((item) => (
          <button type="button" role="tab" aria-selected={tab === item.id} className={tab === item.id ? "active" : ""} key={item.id} onClick={() => setTab(item.id)}>
            {item.label}
          </button>
        ))}
      </div>
      {error && <div className="process-inline-error">{error}</div>}
      {!selectedProjectId ? (
        <div className="process-empty-inline">Select a project to begin.</div>
      ) : loading ? (
        <div className="process-empty-inline">Loading scientific workspace…</div>
      ) : (
        <div className="mp8-content">
          {tab === "models" && (
            <div className="mp8-grid">
              <article className="process-card mp8-card">
                <h3>Scientific approval status</h3>
                <div className="process-status-badge blocked">BLOCKED</div>
                <p>{String(status?.approval_gate ?? "NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION")}</p>
                <p>No dataset may be used for predictive training or model serving until explicit scientific approval is recorded.</p>
                {mlValidation && (
                  <div className="mp8-result">
                    <strong>Protected modeling dataset</strong>
                    <p>{mlValidation.dimensions.rows} rows × {mlValidation.dimensions.columns} columns · {mlValidation.doi_group_count} DOI groups</p>
                    <p>Zero capacity controls: {String((mlValidation.target as Record<string, unknown>).zero_capacity_count ?? "unknown")}</p>
                    <p>Duplicate rows: {mlValidation.duplicate_row_count}</p>
                    <p>SHA-256 verified: {mlValidation.protected_dataset_hash_matches ? "Yes" : "No"}</p>
                    <p>{mlValidation.doi_feature_usage}</p>
                  </div>
                )}
                {phase5Status && (
                  <div className="mp8-result">
                    <strong>Phase 5 exploratory model</strong>
                    {(() => {
                      const exploratory = phase5Status.exploratory_track as Record<string, unknown> | undefined;
                      return (
                        <>
                          <p>Status: {String(exploratory?.decision ?? "NOT RUN")}</p>
                          <p>Observations: {String(exploratory?.observation_count ?? 0)} · DOI groups: {String(exploratory?.doi_group_count ?? 0)}</p>
                          <p>Selected model: {String(exploratory?.selected_model ?? "Not available")}</p>
                          <p>EXPLORATORY — NOT SCIENTIFICALLY VALIDATED. It must not be used for engineering optimization or scientific claims.</p>
                        </>
                      );
                    })()}
                  </div>
                )}
                <form onSubmit={requestApproval}>
                  <button className="process-secondary-button" type="submit" disabled={!mlValidation}>Submit evidence-gated approval request</button>
                </form>
                <form onSubmit={startTraining}>
                  <button className="process-primary-button" type="submit" disabled={!mlValidation}>Run eligible training workflow</button>
                </form>
                {phase5Status?.status === "available" && (
                  <form className="mp8-result" onSubmit={submitExploratoryPrediction}>
                    <strong>EXPLORATORY prediction</strong>
                    <p>Unit-labelled inputs only. This output is not an approved engineering prediction.</p>
                    {Object.keys(predictionInputs).map((name) => (
                      <label className="process-field" key={name}>
                        <span>{name.replace(/_/g, " ")}</span>
                        <input
                          value={predictionInputs[name]}
                          onChange={(event) => setPredictionInputs((current) => ({ ...current, [name]: event.target.value }))}
                          placeholder={name === "support" ? "e.g. SBA-15" : name === "amine1" ? "e.g. PEI" : "Numeric value"}
                        />
                      </label>
                    ))}
                    <button className="process-primary-button" type="submit">Request exploratory prediction</button>
                  </form>
                )}
                {predictionResult && (
                  <div className="mp8-result">
                    <strong>Prediction response</strong>
                    <pre>{JSON.stringify(predictionResult, null, 2)}</pre>
                  </div>
                )}
                {activeScenarioId && (
                  <form className="mp8-result" onSubmit={submitPareto}>
                    <strong>Capture versus energy Pareto grid</strong>
                    <p>Configure a grid with the active scenario ID supplied automatically.</p>
                    <textarea
                      aria-label="Pareto grid inputs"
                      value={paretoJson}
                      onChange={(event) => setParetoJson(event.target.value)}
                      rows={8}
                    />
                    <button className="process-primary-button" type="submit">Run Pareto grid</button>
                  </form>
                )}
                {paretoResult && (
                  <div className="mp8-result">
                    <strong>Pareto result</strong>
                    <pre>{JSON.stringify(paretoResult, null, 2)}</pre>
                  </div>
                )}
              </article>
              <article className="process-card mp8-card">
                <h3>ML workflow readiness</h3>
                <p>Dataset validation, DOI-based GroupKFold configuration, candidate baselines, metrics, registries, leakage guards, and applicability metadata are prepared for activation.</p>
                <p>Training and deployment remain disabled.</p>
                {mlApprovals.map((approval) => (
                  <div className="mp8-result" key={approval.id}>
                    <strong>Approval request</strong>
                    <div className={`process-status-badge ${approval.status === "approved" ? "ready" : "blocked"}`}>{approval.status}</div>
                    {approval.unresolved_evidence.map((item) => <p key={item}>{item}</p>)}
                  </div>
                ))}
                {mlRuns.map((run) => (
                  <div className="mp8-result" key={run.id}>
                    <strong>Training run</strong>
                    <div className={`process-status-badge ${run.status === "completed" ? "ready" : "blocked"}`}>{run.status}</div>
                    {Object.keys(run.summary_metrics).length > 0 && <pre>{JSON.stringify(run.summary_metrics, null, 2)}</pre>}
                    {run.limitations.map((item) => <p key={item}>{item}</p>)}
                  </div>
                ))}
              </article>
            </div>
          )}
          {tab === "adsorbents" && (
            <div className="mp8-grid">
              <form className="process-card mp8-card" onSubmit={addAdsorbent}>
                <h3>Add evidence-backed candidate</h3>
                <label className="process-field"><span>Name</span><input value={adsorbentName} onChange={(event) => setAdsorbentName(event.target.value)} required /></label>
                <label className="process-field"><span>Amine</span><input value={amine} onChange={(event) => setAmine(event.target.value)} /></label>
                <label className="process-field"><span>Support</span><input value={support} onChange={(event) => setSupport(event.target.value)} /></label>
                <label className="process-field"><span>Properties JSON</span><textarea value={propertiesJson} onChange={(event) => setPropertiesJson(event.target.value)} /></label>
                <label className="process-field"><span>Evidence JSON</span><textarea value={evidenceJson} onChange={(event) => setEvidenceJson(event.target.value)} /></label>
                <button className="process-primary-button" type="submit">Save candidate</button>
              </form>
              <article className="process-card mp8-card">
                <h3>Candidate comparison</h3>
                {adsorbents.length === 0 ? <p>No candidates saved.</p> : (
                  <div className="mp8-table-wrap"><table className="mp8-table"><thead><tr><th>Name</th><th>Amine</th><th>Support</th><th>Working capacity</th><th>Missing / incompatibility</th></tr></thead><tbody>
                    {adsorbents.map((item) => {
                      const rank = item.ranking_result as Record<string, unknown>;
                      const rows = Array.isArray(rank.ranking) ? rank.ranking as Array<Record<string, unknown>> : [];
                      const selected = rows.find((row) => row.id === item.id);
                      return <tr key={item.id}><td>{item.name}</td><td>{item.amine ?? "Unspecified"}</td><td>{item.support ?? "Unspecified"}</td><td>{selected ? String(selected.working_capacity ?? "Not calculable") : "Not ranked"}</td><td>{selected ? `${((selected.missing_data as string[] | undefined) ?? []).join(", ") || "None"}${(selected.compatibility_warnings as string[] | undefined)?.length ? "; incompatible conditions" : ""}` : "Not ranked"}</td></tr>;
                    })}
                  </tbody></table></div>
                )}
                <form onSubmit={rankAdsorbents}>
                  <label className="process-field"><span>Weights JSON</span><textarea value={rankJson} onChange={(event) => setRankJson(event.target.value)} /></label>
                  <button className="process-secondary-button" type="submit" disabled={adsorbents.length === 0}>Rank candidates</button>
                </form>
              </article>
            </div>
          )}
          {tab === "optimization" && (
            <article className="process-card mp8-card">
              <h3>Optimization request</h3>
              <p>Run a bounded, preliminary capture optimization using the persisted steady-state capture model and explicit feasibility constraints.</p>
              <form onSubmit={submitOptimization}>
                <label className="process-field"><span>Request JSON</span><textarea value={optimizationJson} onChange={(event) => setOptimizationJson(event.target.value)} /></label>
                <button className="process-primary-button" type="submit">Run optimization</button>
              </form>
              {optimizations.map((run) => {
                const decisionVariables = run.results.decision_variables as Record<string, unknown> | undefined;
                const solverStatus = run.results.solver_status as string | undefined;
                const constraintChecks = run.results.constraint_checks as unknown[] | undefined;
                const baselineObjective = run.results.baseline_objective as number | null | undefined;
                const optimizedObjective = run.results.optimized_objective as number | null | undefined;
                const optimizedCandidate = run.results.optimized_engineering_candidate as Record<string, unknown> | undefined;
                const candidateOutputs = optimizedCandidate?.outputs as Record<string, unknown> | undefined;
                return (
                  <div className="mp8-result" key={run.id}>
                    <strong>{run.objective}</strong>
                    <div className={`process-status-badge ${run.status}`}>{run.status}</div>
                    {run.status === "ready" ? (
                      <div className="mp8-grid">
                        <div><strong>Solver</strong><span>{solverStatus ?? "Solver status unavailable"}</span></div>
                        <div><strong>Local optimum</strong><span>{String(run.method.global_optimality_claim === false)}</span></div>
                        <div><strong>Decision variables</strong><span>{JSON.stringify(decisionVariables ?? {})}</span></div>
                        <div><strong>Baseline objective</strong><span>{baselineObjective == null ? "Unavailable" : String(baselineObjective)}</span></div>
                        <div><strong>Optimized objective</strong><span>{optimizedObjective == null ? "Unavailable" : String(optimizedObjective)}</span></div>
                        {candidateOutputs && (
                          <>
                            <div><strong>Captured CO₂</strong><span>{String(candidateOutputs.captured_co2_kg_s ?? "Unavailable")} kg/s</span></div>
                            <div><strong>Reboiler duty</strong><span>{String(candidateOutputs.reboiler_duty_gj_h ?? "Unavailable")} GJ/h</span></div>
                            <div><strong>Annual gross capture</strong><span>{String(candidateOutputs.annual_gross_capture_tonnes ?? "Unavailable")} t/year</span></div>
                            <div><strong>Cost per tonne</strong><span>{candidateOutputs.cost_per_tonne_captured_usd == null ? "Unavailable" : `${String(candidateOutputs.cost_per_tonne_captured_usd)} USD/t`}</span></div>
                          </>
                        )}
                      </div>
                    ) : (
                      <p>Missing/blocked: {run.missing_inputs.join(", ") || "No details reported"}</p>
                    )}
                    {constraintChecks && constraintChecks.length > 0 && (
                      <details>
                        <summary>Constraint checks</summary>
                        <pre>{JSON.stringify(constraintChecks, null, 2)}</pre>
                      </details>
                    )}
                    <details>
                      <summary>Solver trace and provenance</summary>
                      <pre>{JSON.stringify({ method: run.method, results: run.results, input_snapshot: run.input_snapshot }, null, 2)}</pre>
                    </details>
                  </div>
                );
              })}
            </article>
          )}
          {tab === "tea" && (
            <div className="mp8-grid">
              <article className="process-card mp8-card">
                <h3>Techno-Economic Analysis</h3>
                <p>Supply explicit purchase costs, installation and contingency factors, annual OPEX, lifetime, hours, discount rate, and captured tonnes. No default costs are inserted.</p>
                <form onSubmit={submitTEA}>
                  <label className="process-field"><span>TEA JSON</span><textarea value={teaJson} onChange={(event) => setTeaJson(event.target.value)} /></label>
                  <button className="process-primary-button" type="submit">Run TEA</button>
                </form>
                {teaRuns.map((run) => (
                  <div className="mp8-result" key={run.id}>
                    <strong>TEA run</strong>
                    <div className={`process-status-badge ${run.status}`}>{run.status}</div>
                    {run.missing_inputs.length > 0 && <p>Missing: {run.missing_inputs.join(", ")}</p>}
                    {Object.keys(run.results).length > 0 && <pre>{JSON.stringify(run.results, null, 2)}</pre>}
                  </div>
                ))}
              </article>
              <article className="process-card mp8-card">
                <h3>Carbon Accounting</h3>
                <p>Supply an explicit system boundary, baseline, energy/transport emissions, and captured-CO2 destination fraction.</p>
                <form onSubmit={submitCarbon}>
                  <label className="process-field"><span>Carbon accounting JSON</span><textarea value={carbonJson} onChange={(event) => setCarbonJson(event.target.value)} /></label>
                  <button className="process-primary-button" type="submit">Run carbon accounting</button>
                </form>
                {carbonRuns.map((run) => (
                  <div className="mp8-result" key={run.id}>
                    <strong>Carbon run</strong>
                    <div className={`process-status-badge ${run.status}`}>{run.status}</div>
                    {run.missing_inputs.length > 0 && <p>Missing: {run.missing_inputs.join(", ")}</p>}
                    {Object.keys(run.results).length > 0 && <pre>{JSON.stringify(run.results, null, 2)}</pre>}
                  </div>
                ))}
              </article>
            </div>
          )}
          {tab === "uncertainty" && (
            <article className="process-card mp8-card">
              <h3>Sensitivity & uncertainty</h3>
              <form onSubmit={submitUncertainty}>
                <label className="process-field"><span>Analysis JSON</span><textarea value={uncertaintyJson} onChange={(event) => setUncertaintyJson(event.target.value)} /></label>
                <button className="process-primary-button" type="submit">Run analysis</button>
              </form>
              {uncertainty.map((run) => <div className="mp8-result" key={run.id}><strong>{run.run_type}</strong><pre>{JSON.stringify(run.results, null, 2)}</pre></div>)}
            </article>
          )}
          {tab === "scenarios" && (
            <div className="process-card mp8-card">
              <h3>Scenario comparison</h3>
              <p>Traceable scenario comparisons remain available through Scenario Comparison and preserve missing, incompatible, and version-mismatched results.</p>
            </div>
          )}
          {tab === "decision" && (
            <article className="process-card mp8-card">
              <h3>Traceable decision report</h3>
              <form onSubmit={submitReport}>
                <label className="process-field"><span>Report title</span><input value={reportTitle} onChange={(event) => setReportTitle(event.target.value)} required /></label>
                <label className="process-field"><span>Linked IDs JSON</span><textarea value={reportJson} onChange={(event) => setReportJson(event.target.value)} /></label>
                <button className="process-primary-button" type="submit">Create report</button>
              </form>
              {reports.map((report) => <div className="mp8-result" key={report.id}><strong>{report.title}</strong><pre>{JSON.stringify(report.report, null, 2)}</pre></div>)}
            </article>
          )}
        </div>
      )}
    </section>
  );
}
