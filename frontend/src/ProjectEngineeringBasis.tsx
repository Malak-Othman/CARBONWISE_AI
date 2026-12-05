import { useEffect, useState } from "react";

import {
  getApiErrorMessage,
  getProjectEngineeringBasis,
  type ProjectEngineeringBasis as ProjectEngineeringBasisData,
} from "./api";

const BASIS_STATES = [
  ["imported", "Imported"],
  ["normalized", "Normalized"],
  ["reference-derived", "Reference-derived"],
  ["calculated", "Calculated"],
  ["assumed", "Assumed"],
  ["missing", "Missing"],
  ["ambiguous", "Ambiguous"],
] as const;

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Unavailable";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function sourceLocation(source: Record<string, unknown>): string {
  const worksheet = source.worksheet;
  const cell = source.cell;
  if (worksheet && cell) return `${String(worksheet)}!${String(cell)}`;
  return String(source.file ?? "Source location unavailable");
}

export default function ProjectEngineeringBasis({
  projectId,
  title = "Project engineering basis",
}: {
  projectId: string | null;
  title?: string;
}) {
  const [basis, setBasis] = useState<ProjectEngineeringBasisData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [observationsOpen, setObservationsOpen] = useState(false);
  const [calculatedOpen, setCalculatedOpen] = useState(false);
  const currentBasis = basis?.project_id === projectId ? basis : null;

  useEffect(() => {
    setBasis(null);
    setError(null);
    setObservationsOpen(false);
    setCalculatedOpen(false);
    if (!projectId) {
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    void getProjectEngineeringBasis(projectId)
      .then((result) => {
        if (active) setBasis(result);
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  return (
    <section className="project-engineering-basis surface-card" aria-labelledby="project-engineering-basis-title">
      <div className="surface-card__heading">
        <div>
          <div className="section-kicker">PROJECT-SCOPED · SOURCE-TRACEABLE</div>
          <h3 id="project-engineering-basis-title">{title}</h3>
          <p>Only compatible, explicit user inputs are resolved into active project values.</p>
        </div>
        {currentBasis && <span className="preview-badge">{currentBasis.datasets.length} DATASET{currentBasis.datasets.length === 1 ? "" : "S"}</span>}
      </div>

      {!projectId ? (
        <div className="pipeline-empty">Select a project to load its engineering basis.</div>
      ) : loading ? (
        <div className="pipeline-empty" role="status">Loading this project’s engineering basis…</div>
      ) : error ? (
        <div className="project-error" role="alert">
          <strong>Engineering basis could not be loaded.</strong> {error}
        </div>
      ) : !currentBasis ? (
        <div className="pipeline-empty" role="status">Loading this project’s engineering basis…</div>
      ) : currentBasis ? (
        <>
          <p className="project-engineering-basis__revision">
            Basis revision <code>{currentBasis.revision}</code>
          </p>
          <div className="project-engineering-basis__metrics">
            {BASIS_STATES.map(([key, label]) => (
              <div key={key}>
                <span>{label}</span>
                <strong>{currentBasis.state_counts[key] ?? 0}</strong>
              </div>
            ))}
          </div>
          {currentBasis.datasets.length > 0 && (
            <ul className="project-engineering-basis__datasets">
              {currentBasis.datasets.map((dataset) => (
                <li key={dataset.dataset_id}>
                  <strong>{dataset.filename}</strong>
                  <span>{dataset.field_count} interpreted field(s) · {dataset.status}</span>
                </li>
              ))}
            </ul>
          )}
          {currentBasis.module_gaps && Object.values(currentBasis.module_gaps).some((gaps) => gaps.length > 0) && (
            <div className="project-engineering-basis__gaps">
              <strong>Inputs still missing from explicit project data</strong>
              {Object.entries(currentBasis.module_gaps).filter(([, gaps]) => gaps.length > 0).map(([module, gaps]) => (
                <p key={module}>
                  <span>{module.replace(/_/g, " ")}:</span> {gaps.join(", ")}
                </p>
              ))}
            </div>
          )}
          {currentBasis.scope_ambiguities.length > 0 && (
            <div className="project-engineering-basis__ambiguities" role="status">
              <strong>Conflicting project and entity inputs were not applied</strong>
              {currentBasis.scope_ambiguities.map((item, index) => (
                <p key={`${item.parameter}-${index}`}>
                  <span>{item.parameter.replace(/_/g, " ")}</span> ({item.scopes.join(" vs. ")}): {item.reason}
                </p>
              ))}
            </div>
          )}
          {currentBasis.missing_reported.length > 0 && (
            <details className="project-engineering-basis__missing">
              <summary>Source-reported missing inputs ({currentBasis.missing_reported.length})</summary>
              <ul>
                {currentBasis.missing_reported.map((item, index) => (
                  <li key={`${item.dataset_id}-${index}`}>
                    {item.filename}: {item.reason}
                  </li>
                ))}
              </ul>
            </details>
          )}
          <details
            className="project-engineering-basis__observations"
            onToggle={(event) => setObservationsOpen(event.currentTarget.open)}
          >
            <summary>Imported values and provenance ({currentBasis.observations.length})</summary>
            {observationsOpen && (
              <div className="workbook-import-table-wrap">
                <table className="workbook-import-table">
                  <thead>
                    <tr>
                      <th>Engineering concept</th>
                      <th>Reported</th>
                      <th>Normalized</th>
                      <th>State / classification</th>
                      <th>Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {currentBasis.observations.map((observation) => (
                      <tr key={observation.observation_id}>
                        <td>
                          <strong>{observation.parameter ?? observation.label}</strong>
                          <small>{observation.concept.replace(/_/g, " ")} · {observation.scope}</small>
                        </td>
                        <td>
                          {formatValue(observation.raw_value)}
                          {observation.unit && <small>{observation.unit}</small>}
                        </td>
                        <td>
                          {observation.normalized_value === null
                            ? "Unavailable"
                            : `${observation.normalized_value} ${observation.normalized_unit ?? ""}`}
                          {observation.alternatives.length > 0 && (
                            <small>{JSON.stringify(observation.alternatives)}</small>
                          )}
                        </td>
                        <td>
                          <span className={`workbook-import-status workbook-import-status--${observation.state === "imported" || observation.state === "normalized" ? "mapped" : "unmapped"}`}>
                            {observation.state}
                          </span>
                          <small>{observation.classification} · confidence {observation.confidence === null ? "unavailable" : `${(observation.confidence * 100).toFixed(0)}%`}</small>
                          {observation.issue && <small>{observation.issue}</small>}
                          {observation.assumptions.map((assumption) => <small key={assumption}>Assumption: {assumption}</small>)}
                        </td>
                        <td>
                          <small>{observation.dataset_filename}</small>
                          <small>{sourceLocation(observation.source)}</small>
                          {observation.source_reference && <small>{observation.source_reference}</small>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </details>
          {currentBasis.calculated.length > 0 && (
            <details
              className="project-engineering-basis__calculated"
              onToggle={(event) => setCalculatedOpen(event.currentTarget.open)}
            >
              <summary>Persisted calculation outputs ({currentBasis.calculated.length})</summary>
              {calculatedOpen && (
                <ul>
                  {currentBasis.calculated.map((run) => (
                    <li key={run.run_id}>
                      <strong>{run.calculation_type}</strong> · {run.status} · scenario {run.scenario_id}
                      {run.status === "ready"
                        ? <pre>{JSON.stringify(run.results, null, 2)}</pre>
                        : <span> Missing: {run.missing_inputs.join(", ") || "not reported"}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </details>
          )}
          {currentBasis.warnings.map((warning, index) => (
            <p className="dataset-warning" key={`${warning}-${index}`}>{warning}</p>
          ))}
        </>
      ) : null}
    </section>
  );
}
