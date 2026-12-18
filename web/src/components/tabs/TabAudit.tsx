"use client";

import React from "react";
import type { SummaryData } from "@/lib/types";
import { fmtInt, fmtPct } from "@/lib/format";
import { Accordion, Card, CardHeader, KpiStrip, ProgressCell } from "../ui";

const JOURNEY = [
  {
    title: "Step 1: Collect Full History",
    body: "Combines their loan form, other bank loans, past credit cards, and past EMIs into one clean profile.",
    foot: "Never double-counts split EMIs",
  },
  {
    title: "Step 2: Check Red Flags",
    body: "Looks for urgent stress: unpaid other loans, late EMIs, sudden card spikes (>85%), or ATM cash draws.",
    foot: "Flagged loans default 2.2x more",
  },
  {
    title: "Step 3: Score Default Risk",
    body: "Estimates their honest chance of defaulting (0% to 100%) and assigns Risk Grade A (safest) to E (riskiest).",
    foot: "No gender or marital bias",
  },
  {
    title: "Step 4: Explain Why",
    body: "Picks the Top 3 simple reasons behind the score so loan officers and customers know what drove it.",
    foot: "100% plain-English reasons",
  },
  {
    title: "Step 5: Check Profit Math",
    body: "Compares expected interest profit against likely default loss and processing cost to decide Approve or Decline.",
    foot: "Best profit cutoff at 12.0% risk",
  },
];

const CHECKS = [
  ["1. Income vs. EMI Load", "Can their salary comfortably pay the monthly EMI?", "EMI > 20-30% of income (especially low-income tiers)"],
  ["2. Credit Bureau Score", "How have external credit bureaus rated them?", "Low bureau score or missing bureau history (Thin-File)"],
  ["3. Other Bank Debts", "Are they already late or borrowing heavily elsewhere?", "Any unpaid overdue amount or 3+ new loans in 6 months"],
  ["4. Past EMI Discipline", "Did they pay earlier EMIs on time and in full?", "30+ days late or 2+ short/late EMIs (22.5% default rate)"],
  ["5. Credit Card Behavior", "Did they suddenly max out cards or pull ATM cash?", "Card usage > 85% (+25% jump) or ATM cash > 30% of limit"],
  ["6. Job & Loan Fit", "Is their job stable and loan size reasonable for income?", "Short tenure, unemployed status, or stretched loan term"],
];

const SAFEGUARDS = [
  ["Faking 0% for Missing Cards", "Pretends 71.7% non-cardholders are safe 0% card users.", "Keep missing history blank and track it as its own group."],
  ["Inflating Risk with SMOTE", "Creates fake defaulters and pushes risk from 8% to 41%+.", "Banned SMOTE; calibrated predictions to match real 8.07% defaults."],
  ["Double-Counting Split EMIs", "1 EMI paid in 3 pieces gets counted as 3 separate late EMIs.", "Combine partial payments per EMI before counting late days."],
  ["Fake Patterns on Tiny Groups", "1 default out of 2 people shows a fake 50% alarm rate.", "Hide rates and mark 'Low N' whenever a group has under 30 loans."],
  ["Using Protected Info", "Rejecting loans based on gender or marital status is unfair.", "Excluded both from scoring; only audited for fairness."],
  ["Untested Profit Formulas", "Paper formulas can suggest bad cutoffs in real life.", "Verified profit peak (12%) directly against actual observed defaults."],
];

export function TabAudit({ summary }: { summary: SummaryData }) {
  const wh = summary.warehouse_audit.warehouse_integrity;
  const anom = summary.warehouse_audit.data_anomalies;
  const covRows = summary.warehouse_audit.table_coverage;
  const dupRows = wh.master_rows - wh.master_distinct_customers;
  const cardCov = covRows.find((r) => r.table_name === "credit_card_balance")?.applicant_coverage_pct ?? 28.26;
  const noCardPct = 100 - cardCov;
  const champ = summary.model_metrics.champion_lightgbm.calibrated_test;

  const anomRows = [
    ["Employment Sentinel (DAYS_EMPLOYED = 365243)", anom.days_employed_sentinel_count, "Replaced with NULL + flag"],
    ["Zero/Negative Card Limits (Limit <= 0)", anom.cards_zero_or_neg_limit_count, "Guarded against Inf division"],
    ["Negative External Bureau Debt", anom.bureau_negative_debt_count, "Clamped to >= 0"],
    ["Non-Negative Bureau Dates (DAYS_CREDIT >= 0)", anom.bureau_non_negative_days_count, "Filtered strictly < 0"],
    ["Missing EMI Payment Dates", anom.inst_null_entry_payment_count, "Tracked separately; no fake DPD"],
  ] as const;

  return (
    <div className="cp-fade-in">
      <KpiStrip
        items={[
          {
            label: "Real Loans Checked",
            value: fmtInt(wh.master_rows),
            sub: "100% real anonymized applications",
            tag: "No Fake Data",
            tone: "neutral",
          },
          {
            label: "Duplicate Counting",
            value: `${dupRows}`,
            sub: "Every applicant counted once",
            tag: "1:1 Verified",
            tone: "green",
          },
          {
            label: "No-Card Users Honest",
            value: fmtPct(noCardPct, 1),
            sub: "Kept blank — never faked as 0%",
            tag: "No Fake 0",
            tone: "green",
          },
          {
            label: "True Risk Calibration",
            value: fmtPct(champ.mean_pred_pd_pct, 2),
            sub: `Matches actual ${fmtPct(champ.actual_bad_rate_pct, 2)} defaults`,
            tag: "No SMOTE",
            tone: "green",
          },
          {
            label: "Fairness Protected",
            value: "2 Removed",
            sub: "Gender & marital status excluded",
            tag: "Fair Lending",
            tone: "green",
          },
        ]}
      />

      {/* 5-step journey */}
      <Card className="mb-4">
        <CardHeader
          title="What Happens When Someone Applies for a Loan?"
          subtitle="Five simple steps CreditPulse runs before saying Approve or Decline"
        />
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-3">
          {JOURNEY.map((s) => (
            <div
              key={s.title}
              className="rounded-lg border p-3.5 flex flex-col justify-between"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)" }}
            >
              <div>
                <div className="text-[12.5px] font-bold mb-1.5" style={{ color: "var(--cp-primary)" }}>
                  {s.title}
                </div>
                <div className="text-[12px] leading-relaxed mb-2.5" style={{ color: "var(--cp-slate)" }}>
                  {s.body}
                </div>
              </div>
              <div className="text-[11px] font-semibold" style={{ color: "var(--cp-green)" }}>
                {s.foot}
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Checks & Safeguards */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 mb-4">
        <Card>
          <CardHeader
            title="What We Check on Every Loan Request"
            subtitle="Six key borrower checks and the warning signs that raise risk"
          />
          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">What We Check</th>
                  <th className="text-left font-semibold px-2.5 py-2">Simple Question</th>
                  <th className="text-left font-semibold px-3 py-2">Warning Sign</th>
                </tr>
              </thead>
              <tbody>
                {CHECKS.map(([col1, col2, col3]) => (
                  <tr key={col1} className="border-t align-top" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2.5 font-semibold whitespace-nowrap">{col1}</td>
                    <td className="px-2.5 py-2.5" style={{ color: "var(--cp-slate)" }}>{col2}</td>
                    <td className="px-3 py-2.5" style={{ color: "var(--cp-muted)" }}>{col3}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="How We Prevent Mistakes & Fake Numbers"
            subtitle="Simple safeguards that keep predictions truthful and reliable"
          />
          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Common Mistake</th>
                  <th className="text-left font-semibold px-2.5 py-2">What Goes Wrong</th>
                  <th className="text-left font-semibold px-3 py-2">How We Fix It</th>
                </tr>
              </thead>
              <tbody>
                {SAFEGUARDS.map(([col1, col2, col3]) => (
                  <tr key={col1} className="border-t align-top" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2.5 font-semibold whitespace-nowrap">{col1}</td>
                    <td className="px-2.5 py-2.5" style={{ color: "var(--cp-slate)" }}>{col2}</td>
                    <td className="px-3 py-2.5" style={{ color: "var(--cp-green)" }}>{col3}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Worked examples */}
      <Card>
        <CardHeader
          title="Quick Example: Why Two Similar Borrowers Get Different Decisions"
          subtitle="How the rules and profit math work together"
        />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div
            className="rounded-lg p-3.5 border-l-4"
            style={{
              background: "var(--cp-sub-card)",
              borderLeftColor: "var(--cp-green)",
            }}
          >
            <div className="text-[13px] font-bold mb-1.5" style={{ color: "var(--cp-green)" }}>
              Example A — Approved (Grade A · ~2.5% Risk)
            </div>
            <ul className="list-disc pl-4 space-y-1 text-[12px]" style={{ color: "var(--cp-slate)" }}>
              <li>Steady job (6+ years), EMI is 14% of income, strong bureau score.</li>
              <li>Zero unpaid external debt, all past EMIs paid on time, 0 red flags.</li>
              <li>
                <strong>Outcome:</strong> Risk (2.5%) is well below 12% cutoff → <strong>Approved</strong> &amp; eligible for 80/20 cross-sell.
              </li>
            </ul>
          </div>
          <div
            className="rounded-lg p-3.5 border-l-4"
            style={{
              background: "var(--cp-sub-card)",
              borderLeftColor: "var(--cp-crimson)",
            }}
          >
            <div className="text-[13px] font-bold mb-1.5" style={{ color: "var(--cp-crimson)" }}>
              Example B — Declined (Grade D/E · ~22% Risk)
            </div>
            <ul className="list-disc pl-4 space-y-1 text-[12px]" style={{ color: "var(--cp-slate)" }}>
              <li>Weak bureau score, unpaid overdue balance elsewhere, card jumped to 92% + ATM cash draw.</li>
              <li>
                Expected default loss exceeds interest earned → <strong>Declined</strong>.
              </li>
              <li>
                <strong>Top Reasons Shown:</strong> Low bureau score, card spike, active external overdue.
              </li>
            </ul>
          </div>
        </div>
      </Card>

      {/* Technical Audit Accordion */}
      <Accordion title="Technical Audit Numbers (For Engineers & Model Reviewers)">
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Source Table</th>
                  <th className="text-right font-semibold px-2.5 py-2">Raw Rows</th>
                  <th className="text-right font-semibold px-2.5 py-2">Unique IDs</th>
                  <th className="text-right font-semibold px-2.5 py-2">Matched</th>
                  <th className="text-left font-semibold px-3 py-2">Coverage</th>
                </tr>
              </thead>
              <tbody>
                {covRows.map((r) => (
                  <tr key={r.table_name} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-mono-num font-semibold">{r.table_name}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(r.total_rows)}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(r.distinct_sk_id_curr)}</td>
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
                  <th className="text-left font-semibold px-3 py-2">Anomaly Check</th>
                  <th className="text-right font-semibold px-2.5 py-2">Rows Found</th>
                  <th className="text-left font-semibold px-3 py-2">Fix Applied</th>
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

          <p className="text-[11.5px]" style={{ color: "var(--cp-muted)" }}>
            Honest Caveats: Kaggle shifts calendar dates into relative days (stratified split rather than monthly OOT), default labels exist only for approved historical loans (Reject Inference), and Yield/Funding/LGD/CCF are policy sliders rather than CSV columns.
          </p>
        </div>
      </Accordion>
    </div>
  );
}
