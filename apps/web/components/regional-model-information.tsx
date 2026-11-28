'use client';
import type { GeologyLayer } from './fault-information';

export function RegionalModelInformation({
  properties,
  metadata,
  onClose,
}: {
  properties: Record<string, unknown>;
  metadata?: GeologyLayer['metadata'];
  onClose: () => void;
}) {
  return (
    <section className="fault-information" aria-label="Regional fault-source model">
      <header>
        <span className="overline">INGV EFSM20 · SCIENTIFIC MODEL</span>
        <button aria-label="Close regional model information" onClick={onClose}>
          ×
        </button>
      </header>
      <h2>{String(properties.display_name)}</h2>
      <p className="inspector-note">
        This line is the horizontal projection of a modeled crustal fault source’s top edge. It can be buried.
        It is not a measured surface fault trace or a forecast of a future earthquake.
      </p>
      <dl className="inspector-details">
        <dt>Model source identifier</dt>
        <dd>{String(properties.idfs)}</dd>
        <dt>Original dataset / source codes</dt>
        <dd>
          {String(properties.idds ?? 'Not supplied')} / {String(properties.idsource ?? 'Not supplied')}
        </dd>
        <dt>Published fault name</dt>
        <dd>Not supplied in this model layer; the label uses its source identifier.</dd>
        <dt>Publication</dt>
        <dd>{metadata?.publication}</dd>
        <dt>Acquired</dt>
        <dd>{metadata?.downloaded_at.slice(0, 10)} UTC</dd>
      </dl>
      <details>
        <summary>Original model parameters</summary>
        <p>
          Unmodified source fields. Maximum modeled magnitudes describe source capacity assumptions, not the
          magnitude or date of a future earthquake. Scaling-relation names are not fault names. Consult the
          source documentation for parameter definitions and units.
        </p>
        <dl className="inspector-details">
          {Object.entries(properties)
            .filter(([k]) => !['display_name', 'geometry_role'].includes(k))
            .map(([k, v]) => (
              <div className="detail-pair" key={k}>
                <dt>{k}</dt>
                <dd>{v == null ? 'Not supplied' : String(v)}</dd>
              </div>
            ))}
        </dl>
      </details>
      <p>{metadata?.limitations}</p>
      <p>
        <a href="https://seismofaults.eu/efsm20" target="_blank" rel="noreferrer">
          INGV EFSM20 dataset and documentation ↗
        </a>
      </p>
      <p>
        <a href="https://doi.org/10.13127/efsm20" target="_blank" rel="noreferrer">
          Basili et al. · EFSM20
        </a>{' '}
        ·{' '}
        <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">
          CC BY 4.0
        </a>
      </p>
      <p className="inspector-note">
        Regional source-model coverage is incomplete. This layer is separate from mapped-trace proximity
        calculations and earthquake forecasting.
      </p>
    </section>
  );
}
