'use client';
import type { Forecast, Cell } from './types';
import { Term } from './knowledge';
export function ForecastExplanation({ forecast, cell }: { forecast: Forecast; cell: Cell | null }) {
  return (
    <section className="forecast-explanation" aria-label="Forecast explanation">
      <h3>Understanding this estimate</h3>
      <details open>
        <summary>What does this forecast mean?</summary>
        {cell ? (
          <p>
            A {(100 * cell.probability).toFixed(1)}% probability means the model estimates that chance of at
            least one cataloged magnitude {forecast.magnitude_threshold} or stronger earthquake within cell{' '}
            {cell.id} ({cell.bounds[0]}…{cell.bounds[2]}° E, {cell.bounds[1]}…{cell.bounds[3]}° N), during the
            stated {forecast.horizon_days}-day validity period. It does not mean an earthquake will definitely
            occur and does not estimate damaging shaking.
          </p>
        ) : (
          <p>
            Select a geographic cell to read its actual probability and area. A region-wide probability is
            unavailable; individual cell probabilities are not added.
          </p>
        )}
      </details>
      <details>
        <summary>Why is the probability changing?</summary>
        <p>
          {cell?.baseline_probability != null
            ? `The historical Poisson baseline for this cell is ${(cell.baseline_probability * 100).toFixed(1)}%. The model differs by ${((cell.probability - cell.baseline_probability) * 100).toFixed(1)} percentage points. This comparison is not a measured change between two forecast issuances.`
            : 'Select a cell with a saved historical baseline to inspect the comparison.'}{' '}
          Models use past seismic activity and statistical patterns. This archive has no per-forecast causal
          attribution; a difference is not evidence that a physical trigger has been identified.
        </p>
      </details>
      <details>
        <summary>How reliable is this model?</summary>
        <p>
          Historical evaluation is exploratory, and the active legacy model has a reporting-delay split
          limitation. Upgraded candidates did not outperform the corrected Random Forest reference. There is
          insufficient prospective evidence to claim reliable forecasting improvement.
        </p>
        <Term name="Model calibration" />
      </details>
      <details>
        <summary>What data was used?</summary>
        <p>
          USGS regional catalog available to the pipeline before input cutoff {forecast.input_cutoff}. Model
          version {forecast.model_version}, model {forecast.model_id?.replaceAll('_', ' ')}. Historical
          publication times are incomplete, and the current preferred catalog contains retrospective
          revisions.
        </p>
      </details>
      <details>
        <summary>What are the limitations?</summary>
        <p>
          {forecast.uncertainty || 'A predictive interval was not estimated.'} Catalog completeness, magnitude
          consistency, model assumptions and reporting delays limit interpretation. Rare larger events and
          unsupported time windows cannot be extrapolated from this forecast. No exact future epicenter, date,
          damage probability or official warning is provided.
        </p>
        <Term name="Prediction uncertainty" />
      </details>
    </section>
  );
}
