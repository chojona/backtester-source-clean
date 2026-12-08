"use client";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { api, fmt, type Snapshot } from "@/lib/types";

type LevelRow = {
  name: string;
  level_id: string;
  price: number | null;
  distance_from_last_close: number | null;
  available_at: string | null;
  completeness: string;
  producer: string;
  touch_count: number | null;
  cluster_id: string | null;
  source_session: string;
};
type LevelView = {
  as_of: string;
  clustering: string;
  note: string;
  levels: LevelRow[];
  clusters: { cluster_id: string; level_ids: string[]; band_points: number }[];
};

export default function LevelsPanel({
  snapshot,
  replay,
  target,
}: {
  snapshot: Snapshot | null;
  replay: boolean;
  target: HTMLDivElement | null;
}) {
  const [open, setOpen] = useState(false);
  const [view, setView] = useState<LevelView | null>(null);
  const [error, setError] = useState("");
  const query = snapshot
    ? new URLSearchParams({
        contract: snapshot.contract,
        session: snapshot.session,
        timeframe: snapshot.timeframe,
        display: snapshot.display,
        ...(replay ? { cursor: String(snapshot.cursor) } : {}),
      }).toString()
    : "";

  useEffect(() => {
    if (!open || !query) return;
    const ac = new AbortController();
    setError("");
    api<LevelView>(`levels?${query}`, ac.signal)
      .then((result) => {
        if (!ac.signal.aborted) setView(result);
      })
      .catch((reason: Error) => {
        if (!ac.signal.aborted) {
          setView(null);
          setError(reason.message);
        }
      });
    return () => ac.abort();
  }, [open, query]);

  return (
    <>
      {target &&
        createPortal(
          <button
            type="button"
            aria-label="Level intelligence"
            title="Level intelligence"
            aria-expanded={open}
            aria-controls="level-tools"
            onClick={() => setOpen((value) => !value)}
          >
            Levels
          </button>,
          target,
        )}
      {open && (
        <aside className="level-tools" id="level-tools" aria-label="Level intelligence" data-testid="level-panel">
          <header>
            <strong>Levels</strong>
            <button type="button" aria-label="Close level intelligence" onClick={() => setOpen(false)}>
              ×
            </button>
          </header>
          <p className="auction-caption">
            {view?.note || "Descriptive geometry from the causal snapshot."}
          </p>
          {!snapshot && <p>Waiting for a verified session snapshot.</p>}
          {error && <p role="alert">{error}</p>}
          {view && (
            <>
              <p data-testid="level-cutoff">Cutoff {view.as_of}</p>
              <p data-testid="level-clustering">
                Clustering {view.clustering}
                {view.clusters.length
                  ? ` · ${view.clusters.map((item) => item.level_ids.join(" + ")).join("; ")}`
                  : ""}
              </p>
              <ul className="level-list">
                {view.levels.map((level) => (
                  <li key={level.level_id} data-testid={`level-${level.level_id}`}>
                    <b>{level.name}</b>
                    <span>{fmt(level.price)}</span>
                    <span>
                      {level.distance_from_last_close === null
                        ? "Distance —"
                        : `${level.distance_from_last_close > 0 ? "+" : ""}${fmt(level.distance_from_last_close)} from last close`}
                    </span>
                    <span>{level.completeness}{level.available_at ? ` · ${level.available_at}` : ""}</span>
                    <span>{level.producer}</span>
                    <span>Touches {level.touch_count === null ? "—" : level.touch_count}</span>
                    {level.cluster_id && <span>Near {level.cluster_id}</span>}
                    {level.source_session && <span>Source {level.source_session}</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
        </aside>
      )}
    </>
  );
}
