'use client';
import { useQuery } from '@tanstack/react-query';
type Score = { brier: number; log_loss: number; count_mae: number; count_interval_coverage95: number };
type Report = {
  available: boolean;
  reason?: string;
  created_at: string;
  evidence: string;
  protocol_hash: string;
  report_sha256: string;
  protocol: {
    radius_km: number;
    threshold: number;
    catalog_simulations: number;
    period: string[];
    background: string;
    issuance: string;
  };
  scores: { horizon_days: number; sequence_windows: number; etas: Score; background: Score }[];
  limitations: string[];
};
export function AftershockBenchmark() {
  const q = useQuery({
    queryKey: ['aftershock-development-report'],
    queryFn: async () => {
      const r = await fetch('/api/research/aftershock-benchmark');
      if (!r.ok) throw Error('Benchmark report unavailable');
      return r.json() as Promise<Report>;
    },
    staleTime: 300000,
  });
  const d = q.data;
  return (
    <section className="aftershock-development" aria-label="Aftershock development benchmark">
      <h2>What does the historical evidence show?</h2>
      {q.isLoading && <p>Reading saved research results…</p>}
      {q.isError && <p>{q.error.message}</p>}
      {d && !d.available && <p>{d.reason}</p>}
      {d?.available && (
        <>
          <p>
            {d.evidence}. These are development-period results, separate from the current selected sequence
            and prospective competition.
          </p>
          <p>
            M{d.protocol.threshold}+ within {d.protocol.radius_km} km, clipped to Philippine research bounds;{' '}
            {d.protocol.catalog_simulations} recursive simulated catalogs per case. Model parameters were
            frozen before these sequences. No retraining or promotion.
          </p>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Window</th>
                  <th>Sequences</th>
                  <th>ETAS Brier</th>
                  <th>Background Brier</th>
                  <th>ETAS count MAE</th>
                  <th>Background count MAE</th>
                </tr>
              </thead>
              <tbody>
                {d.scores.map((v) => (
                  <tr key={v.horizon_days}>
                    <td>{v.horizon_days} days</td>
                    <td>{v.sequence_windows}</td>
                    <td>{v.etas.brier.toFixed(4)}</td>
                    <td>{v.background.brier.toFixed(4)}</td>
                    <td>{v.etas.count_mae.toFixed(2)}</td>
                    <td>{v.background.count_mae.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="inspector-note">
            Lower Brier and count error are better. Mixed results and few sequences do not establish reliable
            improvement. Overlapping horizons are assessed separately. RF cell probabilities are not summed
            into an unsupported radius comparison.
          </p>
          <details>
            <summary>Protocol, uncertainty and limitations</summary>
            <p>
              Development main-event period: {d.protocol.period.join(' through ')}. {d.protocol.issuance}.
              Background: {d.protocol.background}.
            </p>
            {d.limitations.map((v) => (
              <p key={v}>{v}</p>
            ))}
            <p className="mono">Protocol {d.protocol_hash}</p>
            <p className="mono">Report SHA256 {d.report_sha256}</p>
          </details>
          <button
            onClick={() => {
              const url = URL.createObjectURL(
                new Blob([JSON.stringify(d, null, 2)], { type: 'application/json' })
              );
              const a = document.createElement('a');
              a.href = url;
              a.download = 'seismoai-aftershock-development-report.json';
              a.click();
              URL.revokeObjectURL(url);
            }}
          >
            Export complete research report
          </button>
        </>
      )}
    </section>
  );
}
