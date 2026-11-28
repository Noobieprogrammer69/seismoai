export type Event = {
  id: string;
  time: string;
  updated: string;
  latitude: number;
  longitude: number;
  depth: number | null;
  magnitude: number;
  magnitude_type: string | null;
  place: string;
  url: string;
  source: string;
  status: string;
  quality?: Record<string, string | number | null>;
};
export type EventPage = { items: Event[]; total: number };
export type Cell = {
  id: string;
  latitude: number;
  longitude: number;
  bounds: number[];
  probability: number;
  baseline_probability?: number;
  probability_change_percentage_points?: number;
  expected_count: number;
  probability_interval95: number[] | null;
};
export type Forecast = {
  id?: string;
  available?: boolean;
  reason?: string;
  issued_at?: string;
  valid_from?: string;
  expires_at?: string;
  input_cutoff?: string;
  model_id?: string;
  model_version?: string;
  horizon_days?: number;
  magnitude_threshold?: number;
  cell_degrees?: number;
  definition?: string;
  uncertainty?: string;
  cells?: Cell[];
  sha256?: string;
};
export type Metric = {
  n: number;
  positives: number;
  brier: number;
  brier_skill?: number;
  log_loss: number;
  pr_auc: number;
  roc_auc: number;
  precision: number;
  recall: number;
  false_positive_rate: number;
  missed_event_rate: number;
  count_mae?: number;
  reliability: { forecast: number; observed: number }[];
  paired_baseline_comparison?: { ci95: (number | null)[]; mean_brier_improvement: number };
};
export type Curve = { epoch: number; training_loss: number; validation_loss: number };
export type Report = {
  feature_importance?: Record<string, { feature: string; value: number }[]>;
  version?: string;
  created_at?: string;
  selected_model?: string;
  promotion_passed?: boolean;
  best_validation_candidate?: string;
  total_seconds?: number;
  resident_memory_mb_end?: number;
  test_results?: Record<string, Metric>;
  selection_results?: Record<string, Metric>;
  splits?: Record<
    string,
    {
      start: string;
      last_issue: string;
      last_label_end: string;
      samples: number;
      positive_samples: number;
      windows: number;
    }
  >;
  training?: Record<
    string,
    { seconds: number; epochs_completed?: number; curves?: Curve[]; parameters?: number; device?: string }
  >;
  limitations?: string[];
  ensemble_weights?: Record<string, number>;
  feature_metadata?: { samples: number; windows: number; dataset_hash: string };
  configuration?: { threshold: number; horizon_days: number; cell_degrees: number };
};
export type DataStatus = {
  global_monitoring?: { finished_at: string; minimum_magnitude: number; limitations: string };
  synchronization_fresh?: boolean;
  records: number;
  source_records: number;
  additional_revisions: number;
  manifest_count: number;
  admin_enabled: boolean;
  quality?: {
    records: number;
    coverage: string[];
    generated_at: string;
    magnitude_types: Record<string, number>;
    missing: Record<string, number>;
    catalog_hash: string;
    magnitude_range: number[];
    depth_range_km: number[];
  };
  last_job?: { status: string; details: Record<string, unknown>; finished_at: string | null };
};
export type Analysis = {
  truncated?: boolean;
  records: number;
  coverage: string[];
  interevent: { hours: string; count: number }[];
  regional: { region: string; count: number }[];
  monthly: { date: string; count: number }[];
  magnitude_frequency: { magnitude: number; count: number }[];
  yearly_completeness: { year: number; count: number; mc_maxc: number | null; b: number | null }[];
  b_value: { b: number | null; standard_error: number | null; n: number };
  mc_maxc: number | null;
  scatter: { magnitude: number; depth: number }[];
  limitations: string;
};
export type System = {
  cpu_threads: number;
  memory_total_gb: number;
  memory_available_gb: number;
  process_memory_mb: number;
  disk_free_gb: number;
  storage_bytes?: Record<string, number>;
  training_device: string;
  database: string;
  scheduler: { status: string; heartbeat?: string };
  notifications_enabled: boolean;
  time: string;
};
