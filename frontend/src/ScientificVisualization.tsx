import { Component, lazy, Suspense, type ReactNode } from "react";

export type VisualizationStatus =
  | "Available"
  | "Illustrative"
  | "Literature-backed"
  | "Engineering calculation"
  | "Requires data"
  | "Unavailable";

export function ScientificStatus({
  status,
  label,
}: {
  status: VisualizationStatus;
  label?: string;
}) {
  return (
    <span className={`scientific-status scientific-status--${status.toLowerCase().replace(/\s+/g, "-")}`}>
      {label ?? status}
    </span>
  );
}

export function ProvenancePanel({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <aside className="scientific-provenance">
      <strong>{title}</strong>
      <div>{children}</div>
    </aside>
  );
}

const LazyMolecularScene = lazy(() =>
  import("./ScientificScenes").then((module) => ({ default: module.MolecularScene })),
);
const LazyProcessScene = lazy(() =>
  import("./ScientificScenes").then((module) => ({ default: module.ProcessScene })),
);

class SceneErrorBoundary extends Component<
  { children: ReactNode; sceneName: string },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error) {
    console.error(`Scientific scene render failed (${this.props.sceneName}):`, error);
  }

  render() {
    if (this.state.failed) {
      return (
        <div className="scientific-fallback" role="alert">
          <strong>{this.props.sceneName} failed to load</strong>
          <p>Reload the page to retry the visualization module.</p>
        </div>
      );
    }
    return this.props.children;
  }
}

function SceneLoading({ sceneName }: { sceneName: string }) {
  return (
    <div className="scientific-scene-loading" role="status" aria-live="polite">
      Loading {sceneName}…
    </div>
  );
}

export function MolecularScene({
  compact = false,
  mode = "explore",
}: {
  compact?: boolean;
  mode?: "explore" | "presentation";
}) {
  return (
    <SceneErrorBoundary sceneName="Molecular scene">
      <Suspense fallback={<SceneLoading sceneName="molecular scene" />}>
        <LazyMolecularScene compact={compact} mode={mode} />
      </Suspense>
    </SceneErrorBoundary>
  );
}

export function ProcessScene({
  selectedEquipment,
  onSelectEquipment,
  resetKey = 0,
  showEquipment = true,
  showStreams = true,
  technologyCode,
  configurationLabel,
  equipmentRecords,
  streamRecords,
}: {
  selectedEquipment: string;
  onSelectEquipment: (equipment: string) => void;
  resetKey?: number;
  showEquipment?: boolean;
  showStreams?: boolean;
  technologyCode?: string | null;
  configurationLabel?: string | null;
  equipmentRecords?: Array<Record<string, unknown>>;
  streamRecords?: Array<Record<string, unknown>>;
}) {
  return (
    <SceneErrorBoundary sceneName="Process scene">
      <Suspense fallback={<SceneLoading sceneName="process scene" />}>
        <LazyProcessScene
          selectedEquipment={selectedEquipment}
          onSelectEquipment={onSelectEquipment}
          resetKey={resetKey}
          showEquipment={showEquipment}
          showStreams={showStreams}
          technologyCode={technologyCode}
          configurationLabel={configurationLabel}
          equipmentRecords={equipmentRecords}
          streamRecords={streamRecords}
        />
      </Suspense>
    </SceneErrorBoundary>
  );
}
