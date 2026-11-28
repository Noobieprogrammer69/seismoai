'use client';
import { useId, useState } from 'react';
import Link from 'next/link';
export const glossary: Record<string, [string, string, string]> = {
  Magnitude: [
    'A measure of earthquake size derived from seismic observations.',
    'A larger number describes a larger event, not the shaking at every location. Different magnitude scales can differ.',
    'measurements',
  ],
  Intensity: [
    'The strength of shaking and its effects at a particular place.',
    'One earthquake has different intensities at different sites. Magnitude alone does not tell you the intensity at home.',
    'measurements',
  ],
  Epicenter: [
    'The point on the surface directly above where an earthquake starts.',
    'A map marker shows this point; it does not show the full rupture area.',
    'earthquakes',
  ],
  Hypocenter: [
    'The underground point where an earthquake rupture begins.',
    'Its depth and position have measurement uncertainty. Rupture can spread beyond this point.',
    'earthquakes',
  ],
  Depth: [
    'How far below the surface the earthquake began, in kilometers.',
    'Depth affects how waves travel. A deeper event is not automatically harmless, and reported depths can be uncertain.',
    'measurements',
  ],
  'Active fault': [
    'A fracture or zone of fractures with geological evidence of relatively recent movement.',
    'Definitions and mapped coverage vary. A mapped line is not the entire fault at depth, and an unmapped area is not necessarily fault-free.',
    'faults',
  ],
  'Fault rupture': [
    'Movement that spreads along part of a fault during an earthquake.',
    'Surface rupture occurs only when movement reaches the ground surface. A mapped segment length is not a predicted rupture length.',
    'faults',
  ],
  'Tectonic plate': [
    'A large moving portion of Earth’s outer rigid shell.',
    'Plate interactions help explain broad patterns of earthquakes. A global boundary model has limited local detail.',
    'plates',
  ],
  'Subduction zone': [
    'A region where one tectonic plate moves beneath another.',
    'Earthquakes can occur along the interface and within the sinking plate. A boundary line does not show slab depth or shaking hazard.',
    'plates',
  ],
  Aftershock: [
    'An earthquake following a larger event in the same general sequence.',
    'Nearby subsequent events are candidates until the sequence is analyzed. Aftershock forecasts describe chances, never guarantees.',
    'sequences',
  ],
  Foreshock: [
    'An earthquake recognized as preceding a larger event in the same sequence.',
    'It can only be identified retrospectively. A small earthquake does not tell us that a larger one is coming.',
    'sequences',
  ],
  'Earthquake swarm': [
    'A concentration of earthquakes in space and time without one clearly dominant event.',
    'Swarm classification needs analysis. Unusual clustering is not a verified precursor of a larger earthquake.',
    'sequences',
  ],
  'Seismic gap': [
    'A section of a fault or boundary described as having comparatively little recent rupture.',
    'A quiet interval alone cannot establish an impending earthquake or a reliable due date.',
    'faults',
  ],
  Seismicity: [
    'The distribution and frequency of earthquakes in a region over time.',
    'Recorded changes can reflect sequences, monitoring changes or reporting delays. More activity is not proof of an imminent large event.',
    'earthquakes',
  ],
  'Ground acceleration': [
    'How quickly ground velocity changes during shaking, often in m/s² or a fraction of gravity.',
    'It depends on source, travel path and local ground conditions; it is not interchangeable with earthquake magnitude.',
    'measurements',
  ],
  'Earthquake probability': [
    'An estimated chance of at least one qualifying event in a defined area and time window.',
    'Read the area, magnitude threshold and validity dates together. It is not a probability of damage and is not a guarantee.',
    'forecasts',
  ],
  'Forecast horizon': [
    'The length of the future period covered by a forecast.',
    'A seven-day forecast applies only to its stated validity dates. Unsupported horizons cannot be inferred from it.',
    'forecasts',
  ],
  'Model calibration': [
    'Agreement between forecast probabilities and observed frequencies over many comparable forecasts.',
    'Among many well-calibrated 10% forecasts, roughly one in ten should have an event. This cannot be assessed from a single success.',
    'forecasts',
  ],
  'Prediction uncertainty': [
    'The range of uncertainty associated with a model estimate and imperfect observations.',
    'An interval may describe only some uncertainty sources. Missing intervals do not mean that an estimate is certain.',
    'forecasts',
  ],
  'Historical baseline': [
    'A simple reference forecast based on past earthquake activity.',
    'Advanced models need comparison against strong baselines using identical regions and held-out periods.',
    'forecasts',
  ],
  ETAS: [
    'Epidemic-Type Aftershock Sequence: a statistical model of background and earthquake-triggered activity.',
    'It models rates and branching sequences. It does not identify exact future earthquakes; the implemented regional variant has documented restrictions.',
    'ai',
  ],
  'Machine learning': [
    'Methods that fit statistical patterns from data.',
    'Forecast skill must be measured on future unseen periods. Complex models can perform worse than simple statistical forecasts.',
    'ai',
  ],
  'Deep learning': [
    'Machine learning using neural networks with multiple learned transformations.',
    'Training a neural network does not establish earthquake predictability. SeismoAI’s upgraded candidates did not beat the corrected Random Forest reference.',
    'ai',
  ],
  'Magnitude completeness': [
    'The magnitude above which a catalog is considered sufficiently complete for a particular analysis.',
    'It changes with location and time. A download threshold is not proof that all qualifying earthquakes were recorded.',
    'measurements',
  ],
  'Brier score': [
    'The mean squared difference between probabilities and whether events occurred.',
    'Lower is better for the same evaluation data. Compare a baseline and uncertainty; a score alone does not establish forecasting skill.',
    'forecasts',
  ],
};
export function Term({ name }: { name: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const item = glossary[name];
  if (!item) return <>{name}</>;
  return (
    <span
      className="term"
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          setOpen(false);
          e.stopPropagation();
        }
      }}
    >
      <span>{name}</span>
      <button
        aria-label={'Explain ' + name}
        aria-controls={id}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        ?
      </button>
      {open && (
        <span className="term-popover" role="note" id={id}>
          <strong>{name}</strong>
          <span>{item[0]}</span>
          <span>{item[1]}</span>
          <Link href={'/learn#' + item[2]}>Read more →</Link>
          <button aria-label={'Close ' + name + ' explanation'} onClick={() => setOpen(false)}>
            Close
          </button>
        </span>
      )}
    </span>
  );
}
const references = [
  ['USGS earthquake glossary', 'https://www.usgs.gov/glossary/earthquake-hazards-program'],
  [
    'USGS: magnitude, energy and intensity',
    'https://www.usgs.gov/programs/earthquake-hazards/earthquake-magnitude-energy-release-and-shaking-intensity',
  ],
  ['PHIVOLCS official earthquake information', 'https://www.phivolcs.dost.gov.ph/'],
  ['PHIVOLCS HazardHunterPH', 'https://hazardhunter.georisk.gov.ph/'],
  ['GEM Global Active Faults Database', 'https://github.com/GEMScienceTools/gem-global-active-faults'],
  ['Bird (2003), plate boundary model', 'https://doi.org/10.1029/2001GC000252'],
];
export function KnowledgeWorkspace({ glossaryOnly = false }: { glossaryOnly?: boolean }) {
  const [search, setSearch] = useState('');
  return (
    <div className="knowledge-workspace">
      <p className="panel-prose">
        Understand the observations before interpreting the forecast. Definitions summarize scientific
        references; they do not replace official advice.
      </p>
      {!glossaryOnly && (
        <div className="learning-topics">
          {[
            [
              'earthquakes',
              'How earthquakes happen',
              'Stress can cause sudden slip along a fault, releasing seismic waves. Catalog epicenters mark where rupture started beneath the surface, rather than the whole area that moved.',
              '/map',
              'Explore recorded earthquakes',
            ],
            [
              'measurements',
              'Magnitude, depth and shaking',
              'Magnitude describes event size. Intensity describes effects at a particular place. Local geology, distance and depth affect shaking; none of these measurements alone establishes building safety.',
              '/historical',
              'Inspect catalog measurements',
            ],
            [
              'faults',
              'How faults work',
              'Strike-slip faults move sideways; normal faults extend the crust; reverse faults shorten it. Oblique movement combines components. Mapped traces are reference geometry with uncertain positions. The nearest fault is not automatically the source of a nearby earthquake.',
              '/faults',
              'Open Fault Line Explorer',
            ],
            [
              'plates',
              'Why the Philippines experiences earthquakes',
              'The region contains interacting plates, subduction zones and crustal faults. Deep earthquakes can occur within descending plates. Global plate outlines simplify this complex setting and do not replace detailed geological mapping.',
              '/tectonics',
              'Explore tectonic boundaries',
            ],
            [
              'sequences',
              'Understanding earthquake sequences',
              'Earthquake sequences often include declining aftershock rates, but activity can vary. Swarms and statistical anomalies are observations, not confirmed warning signs. A foreshock is identified only after a larger event.',
              '/aftershocks',
              'Inspect candidate aftershock activity',
            ],
            [
              'forecasts',
              'How forecasts work',
              'A forecast combines an area, magnitude threshold and future validity period. Evaluate probabilities over many forecasts and compare against historical baselines. SeismoAI has no demonstrated prospective skill and does not issue official warnings.',
              '/forecasting',
              'Read the experimental forecast',
            ],
            [
              'ai',
              'What AI can and cannot do',
              'Algorithms can estimate rates, compare patterns and analyze recorded waves. Training is not evidence of forecasting improvement. Waveform detection happens after an earthquake begins. Exact time, epicenter and magnitude prediction is not established.',
              '/upgrade',
              'Inspect actual research results',
            ],
          ].map(([id, title, text, href, action]) => (
            <section className="learning-topic" id={id} key={id}>
              <h2>{title}</h2>
              <p>{text}</p>
              <Link href={href}>{action} →</Link>
            </section>
          ))}
        </div>
      )}
      <section className="panel-prose">
        <h2>Scientific glossary</h2>
        <label>
          Find a term{' '}
          <input aria-label="Search glossary" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        <div className="glossary-list">
          {Object.entries(glossary)
            .filter(([k]) => k.toLowerCase().includes(search.toLowerCase()))
            .map(([name, [definition, meaning]]) => (
              <details key={name}>
                <summary>{name}</summary>
                <p>{definition}</p>
                <p>{meaning}</p>
              </details>
            ))}
        </div>
      </section>
      <section className="panel-prose">
        <h2>Official resources & references</h2>
        <p>
          For official earthquake and tsunami bulletins and preparedness guidance, follow PHIVOLCS and local
          authorities. SeismoAI outputs are research estimates, not emergency instructions.
        </p>
        <ul>
          {references.map(([name, url]) => (
            <li key={url}>
              <a href={url} target="_blank" rel="noreferrer">
                {name} ↗
              </a>
            </li>
          ))}
        </ul>
        <Link href="/methodology">SeismoAI methodology and limitations →</Link>
      </section>
    </div>
  );
}
