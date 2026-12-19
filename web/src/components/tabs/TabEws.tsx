"use client";

import React, { useMemo, useState } from "react";
import { Download } from "lucide-react";
import {
  FLAG_EWS_ANY,
  FLAG_HAS_CARD,
  FLAG_IS_THIN,
  FLAG_R1,
  FLAG_R2,
  FLAG_R3,
  FLAG_R4,
  triggerCodes,
} from "@/lib/flags";
import { downloadCsv, fmtInt, fmtPct, gradeTone } from "@/lib/format";
import type { PortfolioData, SummaryData } from "@/lib/types";
import {
  Badge,
  Card,
  CardHeader,
  getChartPalette,
  KpiStrip,
  LoadingPortfolioBanner,
  PortfolioErrorCard,
  ProgressCell,
} from "../ui";

const RULE_NAMES: Record<string, string> = {
  R1_BUREAU_OVERDUE_STACK: "R1: External Overdue / Loan Stacking",
  R2_INST_SLIPPAGE: "R2: 30+ DPD or Repeated Late + Short EMIs",
  R3_CARD_UTIL_SPIKE: "R3: Card Utilization >85% (+25% 60d Spike)",
  R4_CARD_ATM_DRAW: "R4: ATM Cash Draws >30% of Limit",
  ANY_EWS_RULE: "Any Rule Triggered",
};

const ROLL_BUCKETS = ["0_Current (0 DPD)", "1_1-30 DPD", "2_31-60 DPD", "3_60+ DPD"];
const ROLL_LABELS = ["Current", "1-30d", "31-60d", "60+d"];

function lerpColor(hexA: string, hexB: string, t: number): string {
  const c = Math.max(0, Math.min(1, t));
  const pa = parseInt(hexA.slice(1), 16);
  const pb = parseInt(hexB.slice(1), 16);
  const ar = (pa >> 16) & 255,
    ag = (pa >> 8) & 255,
    ab = pa & 255;
  const br = (pb >> 16) & 255,
    bg = (pb >> 8) & 255,
    bb = pb & 255;
  return `rgb(${Math.round(ar + (br - ar) * c)}, ${Math.round(ag + (bg - ag) * c)}, ${Math.round(ab + (bb - ab) * c)})`;
}

export function TabEws({
  summary,
  portfolio,
  portfolioLoading,
  portfolioError,
  dark,
}: {
  summary: SummaryData;
  portfolio: PortfolioData | null;
  portfolioLoading: boolean;
  portfolioError: string | null;
  dark: boolean;
}) {
  const p = useMemo(() => getChartPalette(dark), [dark]);
  const [scope, setScope] = useState<"test" | "full">("test");
  const [ruleFilter, setRuleFilter] = useState<string>("ANY");
  const [segmentFilter, setSegmentFilter] = useState<string>("ALL");
  const [minPdPct, setMinPdPct] = useState<number>(8);
  const [maxRows, setMaxRows] = useState<number>(150);

  const anyRow = summary.ews_rule_summary_test.find((r) => r.rule_code === "ANY_EWS_RULE")!;
  const r2Row = summary.ews_rule_summary_test.find((r) => r.rule_code === "R2_INST_SLIPPAGE")!;
  const rulesTable = scope === "test" ? summary.ews_rule_summary_test : summary.ews_rule_summary_full;

  const filteredIndices = useMemo(() => {
    if (!portfolio) return [];
    const { flags, pd, ewsCount } = portfolio.cols;
    const minPd = minPdPct / 100.0;
    const matches: number[] = [];

    for (let i = 0; i < portfolio.n; i++) {
      if (pd[i] < minPd) continue;
      const f = flags[i];

      if (ruleFilter === "ANY" && (f & FLAG_EWS_ANY) === 0) continue;
      if (ruleFilter === "R1" && (f & FLAG_R1) === 0) continue;
      if (ruleFilter === "R2" && (f & FLAG_R2) === 0) continue;
      if (ruleFilter === "R3" && (f & FLAG_R3) === 0) continue;
      if (ruleFilter === "R4" && (f & FLAG_R4) === 0) continue;
      if (ruleFilter === "MULTI" && ewsCount[i] < 2) continue;

      if (segmentFilter === "THIN" && (f & FLAG_IS_THIN) === 0) continue;
      if (segmentFilter === "CARD" && (f & FLAG_HAS_CARD) === 0) continue;
      if (segmentFilter === "THICK" && (f & FLAG_IS_THIN) !== 0) continue;

      matches.push(i);
    }

    matches.sort((a, b) => ewsCount[b] - ewsCount[a] || pd[b] - pd[a]);
    return matches;
  }, [portfolio, ruleFilter, segmentFilter, minPdPct]);

  const { rollGrid, cure31To60Pct, roll60From31To60Pct } = useMemo(() => {
    const map = new Map<string, { pct: number; count: number }>();
    for (const r of summary.roll_rates) {
      map.set(`${r.from_bucket}|${r.to_bucket}`, {
        pct: r.transition_pct,
        count: r.transition_count,
      });
    }
    const grid = ROLL_BUCKETS.map((fromB, rIdx) => ({
      label: ROLL_LABELS[rIdx],
      cells: ROLL_BUCKETS.map((toB, cIdx) => ({
        toLabel: ROLL_LABELS[cIdx],
        cell: map.get(`${fromB}|${toB}`) ?? { pct: 0, count: 0 },
      })),
    }));
    return {
      rollGrid: grid,
      cure31To60Pct: map.get("2_31-60 DPD|0_Current (0 DPD)")?.pct ?? 0,
      roll60From31To60Pct: map.get("2_31-60 DPD|3_60+ DPD")?.pct ?? 0,
    };
  }, [summary.roll_rates]);

  const handleExportCsv = () => {
    if (!portfolio || filteredIndices.length === 0) return;
    const c = portfolio.cols;
    const d = portfolio.dict;
    const headers = [
      "SK_ID_CURR",
      "pd_calibrated",
      "risk_grade",
      "triggers",
      "AMT_CREDIT",
      "bureau_total_overdue",
      "cc_util_last_3m_max",
      "inst_max_dpd_6m",
      "top_reason_1",
    ];
    const rows = filteredIndices.map((idx) => [
      c.id[idx],
      c.pd[idx],
      d.riskGrades[c.grade[idx]],
      triggerCodes(c.flags[idx]),
      c.credit[idx],
      c.overdue[idx],
      c.ccUtil[idx],
      c.dpd6m[idx],
      d.reasons[c.r1[idx]],
    ]);
    downloadCsv("creditpulse_flagged_queue.csv", headers, rows);
  };

  return (
    <div className="cp-fade-in">
      <KpiStrip
        items={[
          {
            label: "Flagged Accounts",
            value: fmtInt(summary.meta.test_flagged_count),
            sub: `${fmtPct((100 * summary.meta.test_flagged_count) / summary.meta.test_count, 1)} of holdout`,
            tag: "Alerted",
            tone: "amber",
          },
          {
            label: "Flagged Default Rate",
            value: fmtPct(anyRow.flagged_bad_rate_pct, 1),
            sub: `vs ${fmtPct(anyRow.eligible_baseline_bad_rate_pct, 1)} baseline`,
            tag: "High Risk",
            tone: "red",
          },
          {
            label: "Risk Lift (Any Rule)",
            value: `${anyRow.risk_lift_vs_eligible.toFixed(2)}x`,
            sub: "vs eligible population",
            tag: "Holdout",
            tone: "green",
          },
          {
            label: "Strongest Rule (R2)",
            value: fmtPct(r2Row.flagged_bad_rate_pct, 1),
            sub: `${r2Row.risk_lift_vs_eligible.toFixed(2)}x lift on eligible base`,
            tag: "EMI Slippage",
            tone: "red",
          },
          {
            label: "2+ Concurrent Rules",
            value: fmtInt(summary.meta.test_multi_flagged_count),
            sub: "Top priority review queue",
            tag: "Urgent",
            tone: "red",
          },
        ]}
      />

      <Card className="mb-4">
        <CardHeader
          title="Deterministic Early-Warning Rules"
          subtitle="Evaluated strictly against each rule's eligible population (missing bureau/card history excluded from denominator)"
          right={
            <select
              aria-label="Dataset Scope"
              value={scope}
              onChange={(e) => setScope(e.target.value as "test" | "full")}
              className="rounded-md border px-2.5 py-1.5 text-[12px] font-medium outline-none cursor-pointer"
              style={{
                background: "var(--cp-sub-card)",
                borderColor: "var(--cp-border)",
                color: "var(--cp-text)",
              }}
            >
              <option value="test">
                Holdout Test ({fmtInt(summary.meta.test_count)} loans)
              </option>
              <option value="full">
                All Applications ({fmtInt(summary.warehouse_audit.warehouse_integrity.master_rows)} loans)
              </option>
            </select>
          }
        />
        <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
          <table className="w-full text-[12px]">
            <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
              <tr>
                <th className="text-left font-semibold px-3 py-2">Rule</th>
                <th className="text-right font-semibold px-2.5 py-2">Coverage</th>
                <th className="text-right font-semibold px-2.5 py-2">Flagged</th>
                <th className="text-right font-semibold px-2.5 py-2">Eligible Bad</th>
                <th className="text-right font-semibold px-2.5 py-2">Flagged Bad</th>
                <th className="text-left font-semibold px-3 py-2">Lift</th>
              </tr>
            </thead>
            <tbody>
              {rulesTable.map((r) => {
                const isTotal = r.rule_code === "ANY_EWS_RULE";
                return (
                  <tr
                    key={r.rule_code}
                    className="border-t"
                    style={{
                      borderColor: "var(--cp-border)",
                      background: isTotal ? "var(--cp-amber-bg)" : "transparent",
                    }}
                  >
                    <td className="px-3 py-2.5 font-semibold whitespace-nowrap">
                      {RULE_NAMES[r.rule_code] ?? r.rule_code}
                    </td>
                    <td className="text-right px-2.5 py-2.5 font-mono-num">{fmtPct(r.eligible_coverage_pct, 1)}</td>
                    <td className="text-right px-2.5 py-2.5 font-mono-num">{fmtInt(r.flagged_count)}</td>
                    <td className="text-right px-2.5 py-2.5 font-mono-num">{fmtPct(r.eligible_baseline_bad_rate_pct, 2)}</td>
                    <td className="text-right px-2.5 py-2.5 font-mono-num font-semibold" style={{ color: "var(--cp-crimson)" }}>
                      {fmtPct(r.flagged_bad_rate_pct, 2)}
                    </td>
                    <td className="px-3 py-2.5">
                      <ProgressCell
                        value={r.risk_lift_vs_eligible}
                        max={3.0}
                        label={`${r.risk_lift_vs_eligible.toFixed(2)}x`}
                        tone={r.risk_lift_vs_eligible >= 2.2 ? "red" : "amber"}
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="mb-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
          <div>
            <label htmlFor="ews-rule" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Rule Filter
            </label>
            <select
              id="ews-rule"
              value={ruleFilter}
              onChange={(e) => setRuleFilter(e.target.value)}
              className="w-full rounded-md border px-2.5 py-1.5 text-[12px] font-medium outline-none"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              <option value="ANY">Any Alert (R1-R4)</option>
              <option value="R1">R1: External Overdue / Stacking</option>
              <option value="R2">R2: Late / Short EMIs</option>
              <option value="R3">R3: Card Spike (&gt;85%)</option>
              <option value="R4">R4: ATM Cash Withdrawal</option>
              <option value="MULTI">2+ Concurrent Rules</option>
            </select>
          </div>
          <div>
            <label htmlFor="ews-seg" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Population
            </label>
            <select
              id="ews-seg"
              value={segmentFilter}
              onChange={(e) => setSegmentFilter(e.target.value)}
              className="w-full rounded-md border px-2.5 py-1.5 text-[12px] font-medium outline-none"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              <option value="ALL">All Customers</option>
              <option value="THIN">Thin-File</option>
              <option value="CARD">Cardholders</option>
              <option value="THICK">Thick-File</option>
            </select>
          </div>
          <div>
            <label htmlFor="ews-pd" className="flex justify-between text-[11px] font-semibold mb-2" style={{ color: "var(--cp-muted)" }}>
              <span>Min PD (%)</span>
              <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{minPdPct}%</span>
            </label>
            <input
              id="ews-pd"
              type="range"
              min={0}
              max={40}
              step={1}
              value={minPdPct}
              onChange={(e) => setMinPdPct(Number(e.target.value))}
              className="cp-slider"
            />
          </div>
          <div>
            <label htmlFor="ews-rows" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Display Limit
            </label>
            <select
              id="ews-rows"
              value={maxRows}
              onChange={(e) => setMaxRows(Number(e.target.value))}
              className="w-full rounded-md border px-2.5 py-1.5 text-[12px] font-medium outline-none"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              <option value={50}>50 rows</option>
              <option value={150}>150 rows</option>
              <option value={500}>500 rows</option>
            </select>
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 xl:grid-cols-[1.35fr_1fr] gap-4">
        <Card>
          <CardHeader
            title={`Investigation Queue (${portfolio ? fmtInt(filteredIndices.length) : "..."})`}
            subtitle="Sorted by concurrent rules triggered, then calibrated PD"
            right={
              portfolio && filteredIndices.length > 0 ? (
                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[11.5px] font-semibold text-white cursor-pointer transition-opacity hover:opacity-90"
                  style={{ background: "var(--cp-primary)" }}
                >
                  <Download size={13} />
                  Export CSV ({fmtInt(filteredIndices.length)})
                </button>
              ) : undefined
            }
          />
          {portfolioError ? (
            <PortfolioErrorCard error={portfolioError} />
          ) : !portfolio || portfolioLoading ? (
            <LoadingPortfolioBanner label="Loading holdout queue..." />
          ) : filteredIndices.length === 0 ? (
            <div
              className="rounded-lg border px-4 py-8 text-center text-[13px]"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-muted)" }}
            >
              No accounts match these filters. Lower Min PD to broaden results.
            </div>
          ) : (
            <div className="overflow-auto max-h-[340px] rounded-lg border cp-scroll" style={{ borderColor: "var(--cp-border)" }}>
              <table className="w-full text-[12px]">
                <thead className="sticky top-0 z-10" style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                  <tr>
                    <th className="text-left font-semibold px-3 py-2">SK_ID_CURR</th>
                    <th className="text-left font-semibold px-2 py-2">PD %</th>
                    <th className="text-center font-semibold px-2 py-2">Grade</th>
                    <th className="text-left font-semibold px-2 py-2">Rules</th>
                    <th className="text-right font-semibold px-2 py-2">Credit (units)</th>
                    <th className="text-left font-semibold px-3 py-2">Top SHAP Driver</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredIndices.slice(0, maxRows).map((idx) => {
                    const c = portfolio.cols;
                    const gradeFull = portfolio.dict.riskGrades[c.grade[idx]] ?? "";
                    const gradeLetter = gradeFull[0] ?? "?";
                    const pdPct = c.pd[idx] * 100;
                    return (
                      <tr key={c.id[idx]} className="border-t hover:bg-black/[0.02] dark:hover:bg-white/[0.02]" style={{ borderColor: "var(--cp-border)" }}>
                        <td className="px-3 py-2 font-mono-num font-semibold">{c.id[idx]}</td>
                        <td className="px-2 py-2">
                          <ProgressCell
                            value={pdPct}
                            max={100}
                            label={`${pdPct.toFixed(1)}%`}
                            tone={pdPct >= 22 ? "red" : pdPct >= 14 ? "amber" : "primary"}
                          />
                        </td>
                        <td className="text-center px-2 py-2">
                          <Badge tone={gradeTone(gradeFull)}>{gradeLetter}</Badge>
                        </td>
                        <td className="px-2 py-2 font-mono-num text-[11px] font-semibold whitespace-nowrap">
                          {triggerCodes(c.flags[idx])}
                        </td>
                        <td className="text-right px-2 py-2 font-mono-num">{fmtInt(c.credit[idx])}</td>
                        <td className="px-3 py-2 text-[11.5px] max-w-[240px] truncate" title={portfolio.dict.reasons[c.r1[idx]]}>
                          {portfolio.dict.reasons[c.r1[idx]]}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Monthly DPD Roll-Rate Matrix"
            subtitle={`From 31-60d: ${fmtPct(cure31To60Pct, 1)} cure to current, ${fmtPct(roll60From31To60Pct, 1)} roll to 60+ DPD`}
          />
          <div className="overflow-x-auto">
            <table className="w-full border-separate border-spacing-1 text-center">
              <thead>
                <tr>
                  <th className="w-16" />
                  {ROLL_LABELS.map((l) => (
                    <th key={l} className="text-[10.5px] font-semibold pb-1 whitespace-nowrap" style={{ color: "var(--cp-muted)" }}>
                      {l}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rollGrid.map((row) => (
                  <tr key={row.label}>
                    <td className="text-left text-[11px] font-semibold pr-1.5 whitespace-nowrap" style={{ color: "var(--cp-slate)" }}>
                      {row.label}
                    </td>
                    {row.cells.map(({ toLabel, cell }) => {
                      const norm = cell.pct / 100.0;
                      const bg =
                        norm < 0.45
                          ? lerpColor(p.heatLow, p.heatMid, norm / 0.45)
                          : lerpColor(p.heatMid, p.primary, (norm - 0.45) / 0.55);
                      const lightText = dark ? norm > 0.35 : norm > 0.55;
                      return (
                        <td
                          key={toLabel}
                          className="rounded-md py-3.5 px-1 transition-transform hover:scale-[1.03]"
                          style={{ background: bg, color: lightText ? "#FFFFFF" : p.text }}
                          title={`${row.label} -> ${toLabel}: ${cell.pct.toFixed(2)}% (${fmtInt(cell.count)})`}
                        >
                          <div className="font-mono-num text-[12px] font-bold leading-tight">
                            {cell.pct.toFixed(1)}%
                          </div>
                          <div className="text-[9.5px] opacity-85 tabular-nums mt-0.5">
                            ({fmtInt(cell.count)})
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="text-center text-[11px] font-medium mt-2" style={{ color: "var(--cp-muted)" }}>
              Next Month DPD (rows = Current Month DPD)
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
