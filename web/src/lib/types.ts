export interface ModelSplitMetrics {
  roc_auc: number;
  gini: number;
  ks_stat: number;
  brier_score: number;
  mean_pred_pd_pct: number;
  actual_bad_rate_pct: number;
  calib_gap_pct?: number;
}

export interface ModelMetrics {
  champion_lightgbm: {
    calibrated_test: ModelSplitMetrics;
    uncalibrated_test?: ModelSplitMetrics;
    score_psi: number;
    top2_decile_capture_pct: number;
  };
  challenger_woe_logreg: {
    uncalibrated_test: ModelSplitMetrics;
    calibrated_test: ModelSplitMetrics;
  };
}

export interface WarehouseAudit {
  warehouse_integrity: {
    master_rows: number;
    master_distinct_customers: number;
    master_amt_credit_sum?: number;
  };
  table_coverage: Array<{
    table_name: string;
    total_rows: number;
    distinct_sk_id_curr: number;
    matched_applicants: number;
    applicant_coverage_pct: number;
  }>;
  data_anomalies: {
    days_employed_sentinel_count: number;
    cards_zero_or_neg_limit_count: number;
    bureau_negative_debt_count: number;
    bureau_non_negative_days_count: number;
    inst_null_entry_payment_count: number;
  };
}

export interface DecileLiftRow {
  decile: number;
  n_accounts: number;
  actual_bads: number;
  actual_bad_rate_pct: number;
  mean_pred_pd_pct: number;
  min_pd_pct: number;
  max_pd_pct: number;
  calib_diff_pct: number;
  bad_share_pct: number;
  cum_bad_capture_pct: number;
  lift: number;
}

export interface MisSegmentRow {
  segment_type: string;
  dim_1: string;
  dim_2: string;
  n_accounts: number;
  bad_count: number;
  total_ead: number;
  bad_rate_pct: number;
  low_sample_flag: boolean;
}

export interface SegmentFairnessRow {
  segment: string;
  n_accounts: number;
  approval_rate_at_10pct_cutoff: number;
  roc_auc: number;
  gini: number;
  ks_stat: number;
  brier_score: number;
  mean_pred_pd_pct: number;
  actual_bad_rate_pct: number;
}

export interface PsiCsiRow {
  metric_name: string;
  kind: string;
  psi_csi_value: number;
  status: string;
}

export interface WoeIvTopRow {
  feature: string;
  missing_pct_train: number;
  iv: number;
  iv_strength: string;
}

export interface EwsRuleSummaryRow {
  rule_code: string;
  description: string;
  eligible_count: number;
  eligible_coverage_pct: number;
  flagged_count: number;
  flagged_pct_of_eligible: number;
  eligible_baseline_bad_rate_pct: number;
  flagged_bad_rate_pct: number;
  risk_lift_vs_eligible: number;
}

export interface RollRateRow {
  from_bucket: string;
  to_bucket: string;
  transition_count: number;
  transition_pct: number;
}

export interface SummaryData {
  meta: {
    test_count: number;
    test_bad_count: number;
    test_bad_rate_pct: number;
    test_total_ead: number;
    test_flagged_count: number;
    test_multi_flagged_count: number;
    sk_id_min: number;
    sk_id_max: number;
    default_sk_id: number;
  };
  model_metrics: ModelMetrics;
  warehouse_audit: WarehouseAudit;
  decile_lift: DecileLiftRow[];
  mis_segments: MisSegmentRow[];
  segment_fairness_audit: SegmentFairnessRow[];
  psi_csi_monitor: PsiCsiRow[];
  woe_iv_top10: WoeIvTopRow[];
  ews_rule_summary_test: EwsRuleSummaryRow[];
  ews_rule_summary_full: EwsRuleSummaryRow[];
  roll_rates: RollRateRow[];
}

export interface PortfolioData {
  n: number;
  dict: {
    contractTypes: string[];
    incomeTypes: string[];
    riskGrades: string[];
    reasons: string[];
  };
  presets: {
    prime: number[];
    thin: number[];
    flagged: number[];
  };
  cols: {
    id: number[];
    flags: number[];
    ewsCount: number[];
    contract: number[];
    incomeType: number[];
    grade: number[];
    income: number[];
    credit: number[];
    dti: Array<number | null>;
    ext2: Array<number | null>;
    overdue: Array<number | null>;
    ccUtil: Array<number | null>;
    dpd6m: Array<number | null>;
    pd: number[];
    pdLr: Array<number | null>;
    r1: number[];
    s1: number[];
    r2: number[];
    s2: number[];
    r3: number[];
    s3: number[];
  };
}

export interface CustomerRecord {
  index: number;
  id: number;
  target: number;
  contractType: string;
  incomeType: string;
  riskGrade: string;
  income: number;
  credit: number;
  dti: number | null;
  ext2: number | null;
  overdue: number | null;
  ccUtil: number | null;
  dpd6m: number | null;
  pd: number;
  pdLr: number | null;
  hasBureau: boolean;
  hasCard: boolean;
  hasInst: boolean;
  isThinFile: boolean;
  r1: boolean;
  r2: boolean;
  r3: boolean;
  r4: boolean;
  ewsAny: boolean;
  ewsCount: number;
  reasons: [string, string, string];
  shaps: [number, number, number];
}
