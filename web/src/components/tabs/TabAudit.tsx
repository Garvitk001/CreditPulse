"use client";

import React from "react";
import type { SummaryData } from "@/lib/types";
import { fmtInt, fmtPct } from "@/lib/format";
import { Card, CardHeader, KpiStrip, ProgressCell } from "../ui";

export function TabAudit({ summary }: { summary: SummaryData }) {
  const wh = summary.warehouse_audit.warehouse_integrity;
  const anom = summary.warehouse_audit.data_anomalies;
  const covRows = summary.warehouse_audit.table_coverage;
  const dupRows = wh.master_rows - wh.master_distinct_customers;
  const cardCov = covRows.find((r) => r.table_name === "credit_card_balance")?.applicant_coverage_pct ?? 0;
  const noCardPct = 100 - cardCov;
  const champ = summary.model_metrics.champion_lightgbm.calibrated_test;
  const anyEws = summary.ews_rule_summary_test.find((r) => r.rule_code === "ANY_EWS_RULE");
  const r2Ews = summary.ews_rule_summary_test.find((r) => r.rule_code === "R2_INST_SLIPPAGE");

  const checks = [
    ["Income & DTI", "AMT_ANNUITY / AMT_INCOME_TOTAL", "Elevated EMI burden in lower income quartiles"],
    ["External Bureau Scores", "EXT_SOURCE_1 / 2 / 3 + missing count", "Low scores or thin bureau coverage"],
    ["External Debt & Velocity", "Active debt ratio, overdue, recent 6m loans", "Any overdue balance or 3+ new loans with >70% active debt"],
    [
      "Installment Discipline",
      "Partial EMIs aggregated before counting DPD",
      `30+ DPD or 2+ late + 1+ underpaid (${r2Ews ? fmtPct(r2Ews.flagged_bad_rate_pct, 1) : "N/A"} test bad rate)`,
    ],
    ["Card Behavior", "Last 3m util max, 60d spike, ATM drawdown", "Util >85% (+25% jump) or ATM cash >30% of limit"],
    ["Employment & Terms", "Age, tenure, sentinel flag, credit/goods ratio", "Short tenure, sentinel status, stretched loan term"],
  ];

  const safeguards = [
    [
      "No fillna(0) on missing cards",
      `Treats ${fmtPct(noCardPct, 1)} non-cardholders as 0% utilization prime users`,
      "Preserve native NaNs + explicit history flags",
    ],
    [
      "Platt calibration instead of SMOTE",
      "Class-weighting or SMOTE inflates predicted PD and breaks Expected Loss",
      `5-fold CV Platt matches ${fmtPct(champ.actual_bad_rate_pct, 2)} base rate`,
    ],
    [
      "Partial-EMI pre-aggregation",
      "Split payments count 1 late EMI as 2-3 separate delinquencies",
      "Group by (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER) first",
    ],
    [
      "Small-sample suppression",
      "Tiny segment cells show noisy rates (e.g. 1/2 = 50%)",
      "Suppress cells with n < 30 as Low N in heatmaps",
    ],
    [
      "No pickle in serving API",
      "pickle.load couples container to sklearn internals and carries RCE risk",
      "FastAPI loads native LightGBM model.txt + JSON Platt parameters",
    ],
    [
      "Strict input & rule parity",
      "Copied bureau scores or dropped EWS clauses distort live decisions",
      "Independent EXT_SOURCE_1/2/3, full R2 clause, SQL thin-file rule",
    ],
  ];

  const anomRows = [
    ["DAYS_EMPLOYED = 365243 sentinel", anom.days_employed_sentinel_count, "Mapped to NULL + is_employed_sentinel flag"],
    ["Card AMT_CREDIT_LIMIT_ACTUAL <= 0", anom.cards_zero_or_neg_limit_count, "Guarded against Inf utilization division"],
    ["Negative bureau debt balance", anom.bureau_negative_debt_count, "Clamped to >= 0"],
    ["Non-negative bureau DAYS_CREDIT", anom.bureau_non_negative_days_count, "Filtered strictly < 0"],
    ["Missing installment payment dates", anom.inst_null_entry_payment_count, "Tracked separately without synthetic DPD"],
  ] as const;

  return (
    <div className="cp-fade-in space-y-4">
      <KpiStrip
        items={[
          {
            label: "Master Rows",
            value: fmtInt(wh.master_rows),
            sub: "Home Credit train applications",
            tag: "Source",
            tone: "neutral",
          },
          {
            label: "Join Fan-Out Duplicates",
            value: `${dupRows}`,
            sub: "1:1 SK_ID_CURR grain verified",
            tag: dupRows === 0 ? "Pass" : "Fail",
            tone: dupRows === 0 ? "green" : "red",
          },
          {
            label: "No-Card Cohort",
            value: fmtPct(noCardPct, 1),
            sub: "Preserved as missing, not 0%",
            tag: "Native NaN",
            tone: "green",
          },
          {
            label: "Mean Calibrated PD",
            value: fmtPct(champ.mean_pred_pd_pct, 2),
            sub: `Observed test bad rate ${fmtPct(champ.actual_bad_rate_pct, 2)}`,
            tag: "Platt CV",
            tone: "green",
          },
          {
            label: "Any EWS Lift (Test)",
            value: anyEws ? `${anyEws.risk_lift_vs_eligible.toFixed(2)}x` : "N/A",
            sub: anyEws ? `${fmtPct(anyEws.flagged_bad_rate_pct, 1)} flagged bad rate` : "",
            tag: "Holdout",
            tone: "amber",
          },
        ]}
      />

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Card>
          <CardHeader title="Feature Groups Evaluated" subtitle="Core underwriting signals derived in sql/01..05" />
          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Group</th>
                  <th className="text-left font-semibold px-2.5 py-2">Implementation</th>
                  <th className="text-left font-semibold px-3 py-2">Risk Signal</th>
                </tr>
              </thead>
              <tbody>
                {checks.map(([a, b, c]) => (
                  <tr key={a} className="border-t align-top" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-semibold whitespace-nowrap">{a}</td>
                    <td className="px-2.5 py-2" style={{ color: "var(--cp-slate)" }}>{b}</td>
                    <td className="px-3 py-2" style={{ color: "var(--cp-muted)" }}>{c}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader title="Engineering Safeguards" subtitle="Concrete bugs prevented across SQL, ML, and serving" />
          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Control</th>
                  <th className="text-left font-semibold px-2.5 py-2">Failure Prevented</th>
                  <th className="text-left font-semibold px-3 py-2">Implementation</th>
                </tr>
              </thead>
              <tbody>
                {safeguards.map(([a, b, c]) => (
                  <tr key={a} className="border-t align-top" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-semibold whitespace-nowrap">{a}</td>
                    <td className="px-2.5 py-2" style={{ color: "var(--cp-slate)" }}>{b}</td>
                    <td className="px-3 py-2" style={{ color: "var(--cp-green)" }}>{c}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Raw Table Coverage & Anomaly Audit" subtitle="Measured directly from Kaggle Home Credit source CSVs via DuckDB" />
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Table</th>
                  <th className="text-right font-semibold px-2.5 py-2">Rows</th>
                  <th className="text-right font-semibold px-2.5 py-2">Matched</th>
                  <th className="text-left font-semibold px-3 py-2">Coverage</th>
                </tr>
              </thead>
              <tbody>
                {covRows.map((r) => (
                  <tr key={r.table_name} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-mono-num font-semibold">{r.table_name}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(r.total_rows)}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(r.matched_applicants)}</td>
                    <td className="px-3 py-2">
                      <ProgressCell value={r.applicant_coverage_pct} max={100} label={fmtPct(r.applicant_coverage_pct, 2)} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Anomaly</th>
                  <th className="text-right font-semibold px-2.5 py-2">Rows</th>
                  <th className="text-left font-semibold px-3 py-2">Handling</th>
                </tr>
              </thead>
              <tbody>
                {anomRows.map(([check, count, fix]) => (
                  <tr key={check} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-medium">{check}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(count)}</td>
                    <td className="px-3 py-2" style={{ color: "var(--cp-muted)" }}>{fix}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </Card>

      <Card>
        <CardHeader title="Known Modeling & Operational Limitations" />
        <ul className="list-disc pl-5 space-y-1.5 text-[12.5px]" style={{ color: "var(--cp-slate)" }}>
          <li>
            <strong>No Out-of-Time (OOT) split:</strong> Kaggle anonymizes dates into relative offsets, so train/cal/test is random stratified. Low PSI does not validate future macro drift.
          </li>
          <li>
            <strong>Reject inference bias:</strong> Observed defaults exist only for originated loans, not declined applications.
          </li>
          <li>
            <strong>1-period profit proxy:</strong> Yield, funding cost, LGD, and CCF are policy assumptions in currency-agnostic units; loan tenor, discounting, taxes, and Basel RWA are excluded.
          </li>
          <li>
            <strong>Proxy features remain:</strong> Gender and marital status are dropped, yet occupation, organization, education, and region rating can act as demographic proxies.
          </li>
          <li>
            <strong>Public demo posture:</strong> No user login is implemented. Do not feed real borrower PII into the public Render endpoint.
          </li>
          <li>
            <strong>Online feature coverage:</strong> The custom scenario form collects core underwriting inputs rather than all 78 warehouse aggregates; omitted fields remain null rather than imputed.
          </li>
        </ul>
      </Card>
    </div>
  );
}
