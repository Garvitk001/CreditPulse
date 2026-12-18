"use client";

import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { SummaryData } from "@/lib/types";
import { fmtBillions, fmtDec, fmtInt, fmtPct } from "@/lib/format";
import {
  Accordion,
  Badge,
  Card,
  CardHeader,
  getChartPalette,
  KpiStrip,
  ProgressCell,
} from "../ui";

const INC_ORDER = ["Q1_Low", "Q2_LowerMid", "Q3_UpperMid", "Q4_High"];
const INC_LABELS = ["Low Income", "Lower-Mid", "Upper-Mid", "High Income"];
const DTI_ORDER = ["<12%", "12-20%", "20-30%", ">30%", "Missing"];

const CC_BUCKETS = [
  { key: "0-30% Util", label: "0-30%" },
  { key: "30-60% Util", label: "30-60%" },
  { key: "60-85% Util", label: "60-85%" },
  { key: ">85% Util", label: ">85%" },
  { key: "Card History (Inactive >3m / Zero Limit)", label: "Inactive" },
  { key: "No Card History", label: "No Card" },
];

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
  const r = Math.round(ar + (br - ar) * c);
  const g = Math.round(ag + (bg - ag) * c);
  const b = Math.round(ab + (bb - ab) * c);
  return `rgb(${r}, ${g}, ${b})`;
}

export function TabMis({ summary, dark }: { summary: SummaryData; dark: boolean }) {
  const [subTab, setSubTab] = useState<"groups" | "psi" | "iv">("groups");
  const p = useMemo(() => getChartPalette(dark), [dark]);

  const champ = summary.model_metrics.champion_lightgbm;
  const chall = summary.model_metrics.challenger_woe_logreg;
  const calM = champ.calibrated_test;
  const whInt = summary.warehouse_audit.warehouse_integrity;
  const topDecileLift = summary.decile_lift.find((d) => d.decile === 1)?.lift ?? 0;
  const psiVal = champ.score_psi;

  // Heatmap matrix for Income x DTI
  const { hmGrid, hmMin, hmMax } = useMemo(() => {
    const map = new Map<string, { n: number; rate: number; low: boolean }>();
    let min = Infinity;
    let max = -Infinity;
    for (const row of summary.mis_segments) {
      if (row.segment_type !== "Income_x_DTI") continue;
      map.set(`${row.dim_1}|${row.dim_2}`, {
        n: row.n_accounts,
        rate: row.bad_rate_pct,
        low: row.low_sample_flag,
      });
      if (!row.low_sample_flag) {
        if (row.bad_rate_pct < min) min = row.bad_rate_pct;
        if (row.bad_rate_pct > max) max = row.bad_rate_pct;
      }
    }
    const grid = INC_ORDER.map((incKey, rIdx) => ({
      label: INC_LABELS[rIdx],
      cells: DTI_ORDER.map((dtiKey) => ({
        dtiKey,
        cell: map.get(`${incKey}|${dtiKey}`) ?? null,
      })),
    }));
    return {
      hmGrid: grid,
      hmMin: Number.isFinite(min) ? min : 4,
      hmMax: Number.isFinite(max) ? max : 14,
    };
  }, [summary.mis_segments]);

  const decileChartData = useMemo(
    () =>
      summary.decile_lift.map((d) => ({
        label: `D${d.decile}`,
        actual: Number(d.actual_bad_rate_pct.toFixed(2)),
        predicted: Number(d.mean_pred_pd_pct.toFixed(2)),
        count: d.n_accounts,
        lift: d.lift,
      })),
    [summary.decile_lift]
  );

  const ccChartData = useMemo(() => {
    const map = new Map<string, number>();
    for (const row of summary.mis_segments) {
      if (row.segment_type === "Card_Utilization_Cohort") {
        map.set(`${row.dim_1}|${row.dim_2}`, Number(row.bad_rate_pct.toFixed(2)));
      }
    }
    return CC_BUCKETS.map((b) => ({
      label: b.label,
      thick: map.get(`${b.key}|Thick-File`) ?? 0,
      thin: map.get(`${b.key}|Thin-File`) ?? 0,
    }));
  }, [summary.mis_segments]);

  const benchmarkRows = [
    {
      name: "Baseline LogReg (Raw)",
      auc: chall.uncalibrated_test.roc_auc,
      ks: chall.uncalibrated_test.ks_stat,
      err: chall.uncalibrated_test.brier_score,
      avgPred: chall.uncalibrated_test.mean_pred_pd_pct,
      highlight: false,
    },
    {
      name: "Baseline LogReg (Calibrated)",
      auc: chall.calibrated_test.roc_auc,
      ks: chall.calibrated_test.ks_stat,
      err: chall.calibrated_test.brier_score,
      avgPred: chall.calibrated_test.mean_pred_pd_pct,
      highlight: false,
    },
    {
      name: "Final LightGBM (Calibrated)",
      auc: calM.roc_auc,
      ks: calM.ks_stat,
      err: calM.brier_score,
      avgPred: calM.mean_pred_pd_pct,
      highlight: true,
    },
  ];

  return (
    <div className="cp-fade-in">
      <KpiStrip
        items={[
          {
            label: "Unseen Loans Tested",
            value: fmtInt(summary.meta.test_count),
            sub: `${fmtBillions(summary.meta.test_total_ead)} value (of ${fmtInt(whInt.master_rows)} total)`,
            tag: "15% Holdout",
            tone: "neutral",
          },
          {
            label: "Actual Defaults",
            value: fmtPct(calM.actual_bad_rate_pct),
            sub: `${fmtInt(summary.meta.test_bad_count)} borrowers defaulted`,
            tag: "Observed",
            tone: "amber",
          },
          {
            label: "Model Prediction (PD)",
            value: fmtPct(calM.mean_pred_pd_pct),
            sub: `AUC ${calM.roc_auc.toFixed(3)} · KS ${calM.ks_stat.toFixed(2)}`,
            tag: "Calibrated",
            tone: "green",
          },
          {
            label: "Top 20% Catch Rate",
            value: fmtPct(champ.top2_decile_capture_pct, 1),
            sub: "Defaults caught in riskiest 20%",
            tag: `${topDecileLift.toFixed(1)}x Top Lift`,
            tone: "green",
          },
          {
            label: "Score Drift (PSI)",
            value: psiVal < 0.1 ? "Stable" : "Monitor",
            sub: `PSI ${psiVal.toFixed(5)} (<0.10 = safe)`,
            tag: psiVal < 0.1 ? "Pass" : "Check",
            tone: psiVal < 0.1 ? "green" : "amber",
          },
        ]}
      />

      {/* Row 1: Heatmap + Decile Calibration */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 mb-4">
        <Card>
          <CardHeader
            title="Where Defaults Concentrate"
            subtitle="Default rate by income group and EMI burden (307,511 loans)"
          />
          <div className="overflow-x-auto">
            <table className="w-full border-separate border-spacing-1 text-center">
              <thead>
                <tr>
                  <th className="w-24 text-left text-[11px] font-semibold pb-1" style={{ color: "var(--cp-muted)" }} />
                  {DTI_ORDER.map((d) => (
                    <th
                      key={d}
                      className="text-[11px] font-semibold pb-1 whitespace-nowrap"
                      style={{ color: "var(--cp-muted)" }}
                    >
                      {d}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {hmGrid.map((row) => (
                  <tr key={row.label}>
                    <td
                      className="text-left text-[11.5px] font-semibold pr-2 whitespace-nowrap"
                      style={{ color: "var(--cp-slate)" }}
                    >
                      {row.label}
                    </td>
                    {row.cells.map(({ dtiKey, cell }) => {
                      if (!cell) {
                        return (
                          <td
                            key={dtiKey}
                            className="rounded-md py-3 px-1.5 text-[11px]"
                            style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}
                          >
                            N/A
                          </td>
                        );
                      }
                      if (cell.low) {
                        return (
                          <td
                            key={dtiKey}
                            className="rounded-md py-3 px-1.5 text-[10.5px] font-medium tabular-nums"
                            style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)", border: "1px dashed var(--cp-border)" }}
                            title={`Suppressed: sample size n=${cell.n} < 30`}
                          >
                            <div>Low N</div>
                            <div className="opacity-80">(n={cell.n})</div>
                          </td>
                        );
                      }
                      const norm = (cell.rate - hmMin) / Math.max(hmMax - hmMin, 0.1);
                      const bg =
                        norm < 0.5
                          ? lerpColor(p.heatLow, p.heatMid, norm * 2)
                          : lerpColor(p.heatMid, p.heatHigh, (norm - 0.5) * 2);
                      const lightText = dark ? norm > 0.35 : norm > 0.62;
                      return (
                        <td
                          key={dtiKey}
                          className="rounded-md py-3 px-1.5 transition-transform hover:scale-[1.03] cursor-default"
                          style={{
                            background: bg,
                            color: lightText ? "#FFFFFF" : p.text,
                          }}
                          title={`${row.label} · DTI ${dtiKey}: ${cell.rate.toFixed(2)}% default rate (${fmtInt(cell.n)} loans)`}
                        >
                          <div className="font-mono-num text-[12px] font-bold leading-tight">
                            {cell.rate.toFixed(1)}%
                          </div>
                          <div className="text-[10px] opacity-85 tabular-nums mt-0.5">
                            ({fmtInt(cell.n)})
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="text-center text-[11px] font-medium mt-2" style={{ color: "var(--cp-muted)" }}>
              EMI as % of Income (DTI)
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Does the Model Match Reality?"
            subtitle="D1 (riskiest 10%) to D10 (safest 10%) — predicted vs. actual defaults"
          />
          <div className="h-[268px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={decileChartData} margin={{ top: 10, right: 12, left: -12, bottom: 2 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={p.grid} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: p.muted }} axisLine={{ stroke: p.border }} tickLine={false} />
                <YAxis
                  tick={{ fontSize: 11, fill: p.muted }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v) => `${v}%`}
                />
                <Tooltip
                  contentStyle={{
                    background: p.tooltipBg,
                    border: "none",
                    borderRadius: 8,
                    color: p.tooltipText,
                    fontSize: 12,
                  }}
                  itemStyle={{ color: p.tooltipText }}
                  labelStyle={{ fontWeight: 700, marginBottom: 4, color: p.tooltipText }}
                  formatter={(value: number, name: string) => [`${value.toFixed(2)}%`, name]}
                />
                <Legend wrapperStyle={{ fontSize: 11.5, paddingBottom: 4 }} verticalAlign="top" align="left" />
                <Bar dataKey="actual" name="Actual Default %" fill={p.primary} radius={[4, 4, 0, 0]} maxBarSize={36} fillOpacity={0.9} />
                <Line
                  type="monotone"
                  dataKey="predicted"
                  name="Model Predicted %"
                  stroke={p.crimson}
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: p.crimson, stroke: p.card, strokeWidth: 1.5 }}
                  activeDot={{ r: 6 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Row 2: Card Usage & Benchmark / Governance */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div>
          <Card>
            <CardHeader
              title="Card Usage & New-to-Credit Risk"
              subtitle="Borrowers without cards (11% default) stay separate from low users (5.6%)"
            />
            <div className="h-[270px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={ccChartData} margin={{ top: 10, right: 12, left: -12, bottom: 2 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={p.grid} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: p.muted }} axisLine={{ stroke: p.border }} tickLine={false} />
                  <YAxis
                    tick={{ fontSize: 11, fill: p.muted }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => `${v}%`}
                  />
                  <Tooltip
                    contentStyle={{
                      background: p.tooltipBg,
                      border: "none",
                      borderRadius: 8,
                      color: p.tooltipText,
                      fontSize: 12,
                    }}
                    itemStyle={{ color: p.tooltipText }}
                    labelStyle={{ fontWeight: 700, marginBottom: 4, color: p.tooltipText }}
                    formatter={(value: number, name: string) => [`${value.toFixed(2)}%`, name]}
                  />
                  <Legend wrapperStyle={{ fontSize: 11.5, paddingBottom: 4 }} verticalAlign="top" align="left" />
                  <Bar dataKey="thick" name="Has Credit File" fill={p.secondary} radius={[3, 3, 0, 0]} maxBarSize={28} />
                  <Bar dataKey="thin" name="New to Credit (Thin-File)" fill={p.crimson} radius={[3, 3, 0, 0]} maxBarSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Accordion title="Quick Guide: Simple Meaning of Terms">
            <ul className="list-disc pl-5 space-y-1">
              <li>
                <strong>PD (Default Rate Prediction):</strong> Chance (0–100%) a borrower defaults within 12 months.
              </li>
              <li>
                <strong>AUC / KS:</strong> How well the model separates risky borrowers from safe ones (higher = better).
              </li>
              <li>
                <strong>PSI (Drift Check):</strong> Checks if new borrowers differ from training data (<code className="font-mono-num">&lt; 0.10</code> means safe).
              </li>
              <li>
                <strong>Thin-File:</strong> Borrowers with little or no external credit bureau history.
              </li>
            </ul>
          </Accordion>
        </div>

        <Card>
          <CardHeader
            title="Model Benchmark & Fairness Audit"
            subtitle="LightGBM vs. baseline scorecard on 46,127 unseen loans"
          />

          {/* Benchmark table */}
          <div className="overflow-x-auto rounded-lg border mb-4" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead>
                <tr style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                  <th className="text-left font-semibold px-3 py-2">Model</th>
                  <th className="text-right font-semibold px-2.5 py-2">AUC</th>
                  <th className="text-right font-semibold px-2.5 py-2">KS</th>
                  <th className="text-right font-semibold px-2.5 py-2">Error (Brier)</th>
                  <th className="text-right font-semibold px-3 py-2">Avg Pred</th>
                </tr>
              </thead>
              <tbody>
                {benchmarkRows.map((r) => (
                  <tr
                    key={r.name}
                    className="border-t"
                    style={{
                      borderColor: "var(--cp-border)",
                      background: r.highlight ? "var(--cp-green-bg)" : "transparent",
                    }}
                  >
                    <td className="px-3 py-2 font-medium whitespace-nowrap" style={{ color: "var(--cp-text)" }}>
                      {r.name}
                      {r.highlight && <span className="ml-2"><Badge tone="green">Champion</Badge></span>}
                    </td>
                    <td className="text-right px-2.5 py-2 font-mono-num font-semibold">{r.auc.toFixed(4)}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{r.ks.toFixed(4)}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{r.err.toFixed(4)}</td>
                    <td className="text-right px-3 py-2 font-mono-num">{fmtPct(r.avgPred, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Sub-tabs */}
          <div
            className="inline-flex rounded-lg p-1 gap-1 mb-3"
            style={{ background: "var(--cp-tab-rail)" }}
          >
            {(
              [
                { id: "groups", label: "Customer Groups" },
                { id: "psi", label: "Drift Check (PSI)" },
                { id: "iv", label: "Top Risk Signals (IV)" },
              ] as const
            ).map((t) => {
              const active = subTab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setSubTab(t.id)}
                  className="px-3 py-1.5 rounded-md text-[11.5px] font-semibold cursor-pointer transition-all"
                  style={{
                    background: active ? "var(--cp-card)" : "transparent",
                    color: active ? "var(--cp-primary)" : "var(--cp-slate)",
                    boxShadow: active ? "0 1px 2px rgba(15,23,42,0.12)" : "none",
                  }}
                >
                  {t.label}
                </button>
              );
            })}
          </div>

          <div className="overflow-auto max-h-[225px] rounded-lg border cp-scroll" style={{ borderColor: "var(--cp-border)" }}>
            {subTab === "groups" && (
              <table className="w-full text-[12px]">
                <thead className="sticky top-0" style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                  <tr>
                    <th className="text-left font-semibold px-3 py-2">Group</th>
                    <th className="text-right font-semibold px-2 py-2">Loans</th>
                    <th className="text-right font-semibold px-2 py-2">Appr@10%</th>
                    <th className="text-right font-semibold px-2 py-2">AUC</th>
                    <th className="text-right font-semibold px-2 py-2">Pred</th>
                    <th className="text-right font-semibold px-3 py-2">Actual</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.segment_fairness_audit.map((row) => (
                    <tr key={row.segment} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                      <td className="px-3 py-2 font-medium whitespace-nowrap">{row.segment}</td>
                      <td className="text-right px-2 py-2 font-mono-num">{fmtInt(row.n_accounts)}</td>
                      <td className="text-right px-2 py-2 font-mono-num">{fmtPct(row.approval_rate_at_10pct_cutoff, 1)}</td>
                      <td className="text-right px-2 py-2 font-mono-num">{row.roc_auc.toFixed(3)}</td>
                      <td className="text-right px-2 py-2 font-mono-num">{fmtPct(row.mean_pred_pd_pct, 2)}</td>
                      <td className="text-right px-3 py-2 font-mono-num">{fmtPct(row.actual_bad_rate_pct, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {subTab === "psi" && (
              <table className="w-full text-[12px]">
                <thead className="sticky top-0" style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                  <tr>
                    <th className="text-left font-semibold px-3 py-2">Signal</th>
                    <th className="text-left font-semibold px-2 py-2">Type</th>
                    <th className="text-right font-semibold px-2 py-2">Drift</th>
                    <th className="text-right font-semibold px-3 py-2">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.psi_csi_monitor.map((row) => (
                    <tr key={row.metric_name} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                      <td className="px-3 py-2 font-medium font-mono-num text-[11.5px]">{row.metric_name}</td>
                      <td className="px-2 py-2" style={{ color: "var(--cp-muted)" }}>{row.kind}</td>
                      <td className="text-right px-2 py-2 font-mono-num">{row.psi_csi_value.toFixed(5)}</td>
                      <td className="text-right px-3 py-2">
                        <Badge tone={row.status.toLowerCase().includes("stable") || row.status.toLowerCase().includes("pass") ? "green" : "amber"}>
                          {row.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {subTab === "iv" && (
              <table className="w-full text-[12px]">
                <thead className="sticky top-0" style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                  <tr>
                    <th className="text-left font-semibold px-3 py-2">Feature</th>
                    <th className="text-right font-semibold px-2 py-2">Missing</th>
                    <th className="text-left font-semibold px-2 py-2">IV</th>
                    <th className="text-right font-semibold px-3 py-2">Strength</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.woe_iv_top10.map((row) => (
                    <tr key={row.feature} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                      <td className="px-3 py-2 font-mono-num text-[11.5px] font-medium">{row.feature}</td>
                      <td className="text-right px-2 py-2 font-mono-num">{fmtDec(row.missing_pct_train, 1)}%</td>
                      <td className="px-2 py-2">
                        <ProgressCell value={row.iv} max={0.7} label={row.iv.toFixed(3)} />
                      </td>
                      <td className="text-right px-3 py-2">
                        <Badge tone={row.iv >= 0.3 ? "green" : row.iv >= 0.1 ? "amber" : "neutral"}>
                          {row.iv_strength}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
