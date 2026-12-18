"use client";

import React, { useMemo, useState } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fmtBillions, fmtInt, fmtMillions, fmtPct, gradeTone } from "@/lib/format";
import { simulatePortfolioCutoffs, type EadMode } from "@/lib/simulator";
import type { PortfolioData, SummaryData } from "@/lib/types";
import {
  Accordion,
  Badge,
  Card,
  CardHeader,
  getChartPalette,
  KpiStrip,
  LoadingPortfolioBanner,
  ProgressCell,
} from "../ui";

interface Preset {
  label: string;
  cutoff: number;
  yieldPct: number;
  cofPct: number;
  lgdPct: number;
  opsCost: number;
  ccfPct: number;
}

const PRESETS: Preset[] = [
  {
    label: "Standard Policy (18% Yield, 8% Funding, 70% LGD)",
    cutoff: 12.0,
    yieldPct: 18.0,
    cofPct: 8.0,
    lgdPct: 70.0,
    opsCost: 1500,
    ccfPct: 65,
  },
  {
    label: "Recession Stress (18% Yield, 10% Funding, 85% LGD)",
    cutoff: 7.5,
    yieldPct: 18.0,
    cofPct: 10.0,
    lgdPct: 85.0,
    opsCost: 1500,
    ccfPct: 75,
  },
  {
    label: "Growth Mode (22% Yield, 7% Funding, 60% LGD)",
    cutoff: 19.0,
    yieldPct: 22.0,
    cofPct: 7.0,
    lgdPct: 60.0,
    opsCost: 1500,
    ccfPct: 60,
  },
  {
    label: "Loss-Making Rate (10% Yield, 14% Funding → Reject All)",
    cutoff: 0.0,
    yieldPct: 10.0,
    cofPct: 14.0,
    lgdPct: 70.0,
    opsCost: 1500,
    ccfPct: 65,
  },
  {
    label: "Custom Sliders",
    cutoff: 12.0,
    yieldPct: 18.0,
    cofPct: 8.0,
    lgdPct: 70.0,
    opsCost: 1500,
    ccfPct: 65,
  },
];

export function TabCutoff({
  summary,
  portfolio,
  portfolioLoading,
  dark,
}: {
  summary: SummaryData;
  portfolio: PortfolioData | null;
  portfolioLoading: boolean;
  dark: boolean;
}) {
  const p = useMemo(() => getChartPalette(dark), [dark]);
  const [scenario, setScenario] = useState<string>(PRESETS[0].label);
  const [eadMode, setEadMode] = useState<EadMode>("contract_aware");

  const [cutoffPct, setCutoffPct] = useState<number>(12.0);
  const [yieldPct, setYieldPct] = useState<number>(18.0);
  const [cofPct, setCofPct] = useState<number>(8.0);
  const [lgdPct, setLgdPct] = useState<number>(70.0);
  const [opsCost, setOpsCost] = useState<number>(1500);
  const [ccfPct, setCcfPct] = useState<number>(65);

  const handleScenarioChange = (nextLabel: string) => {
    setScenario(nextLabel);
    const preset = PRESETS.find((x) => x.label === nextLabel);
    if (preset && nextLabel !== "Custom Sliders") {
      setCutoffPct(preset.cutoff);
      setYieldPct(preset.yieldPct);
      setCofPct(preset.cofPct);
      setLgdPct(preset.lgdPct);
      setOpsCost(preset.opsCost);
      setCcfPct(preset.ccfPct);
    }
  };

  const sim = useMemo(() => {
    if (!portfolio) return null;
    return simulatePortfolioCutoffs(portfolio, {
      selectedCutoffPct: cutoffPct,
      yieldPct,
      cofPct,
      lgdPct,
      opsCost,
      ccfPct,
      eadMode,
    });
  }, [portfolio, cutoffPct, yieldPct, cofPct, lgdPct, opsCost, ccfPct, eadMode]);

  const profitChartData = useMemo(
    () =>
      sim?.curve.map((r) => ({
        cutoff: r.cutoffPct,
        expected: Number((r.netExpectedProfit / 1e6).toFixed(2)),
        realized: Number((r.realizedNetProfit / 1e6).toFixed(2)),
        approvalRate: r.approvalRatePct,
        badRate: r.approvedBadRatePct,
      })) ?? [],
    [sim]
  );

  // Snap vertical reference lines to the closest curve x-value so Recharts always renders them cleanly
  const nearestCurveX = (target: number): number => {
    if (profitChartData.length === 0) return target;
    let best = profitChartData[0].cutoff;
    let bestDiff = Math.abs(best - target);
    for (let i = 1; i < profitChartData.length; i++) {
      const diff = Math.abs(profitChartData[i].cutoff - target);
      if (diff < bestDiff) {
        bestDiff = diff;
        best = profitChartData[i].cutoff;
      }
    }
    return best;
  };

  const optX = sim ? sim.optimal.cutoffPct : 12.0;
  const breakEvenPct = sim ? Number((sim.optimal.breakevenPd * 100).toFixed(2)) : 0;
  const isNearOpt = sim ? Math.abs(optX - cutoffPct) <= 0.5 : false;
  const profitTone = !sim
    ? "neutral"
    : sim.current.netExpectedProfit > 0
      ? "green"
      : sim.current.netExpectedProfit === 0
        ? "neutral"
        : "red";

  return (
    <div className="cp-fade-in">
      {/* Controls */}
      <Card className="mb-4">
        <CardHeader
          title="Policy Controls"
          subtitle="Choose a stress-test preset or tune risk cutoff and unit economics"
        />
        <div className="grid grid-cols-1 md:grid-cols-[1.25fr_1fr] gap-3 mb-4">
          <div>
            <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Policy Scenario Preset
            </label>
            <select
              value={scenario}
              onChange={(e) => handleScenarioChange(e.target.value)}
              className="w-full rounded-md border px-2.5 py-2 text-[12.5px] font-medium outline-none cursor-pointer"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              {PRESETS.map((pr) => (
                <option key={pr.label} value={pr.label}>
                  {pr.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Loan Exposure Basis
            </label>
            <select
              value={eadMode}
              onChange={(e) => setEadMode(e.target.value as EadMode)}
              className="w-full rounded-md border px-2.5 py-2 text-[12.5px] font-medium outline-none cursor-pointer"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              <option value="contract_aware">Contract-Aware (Loans = 100%, Credit Lines = CCF%)</option>
              <option value="flat_principal">Uniform Principal (All = 100% of Credit)</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 items-end">
          <div>
            <label className="flex justify-between text-[11px] font-semibold mb-2" style={{ color: "var(--cp-muted)" }}>
              <span>Max Risk (%)</span>
              <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{cutoffPct.toFixed(1)}%</span>
            </label>
            <input
              type="range"
              min={0}
              max={35}
              step={0.5}
              value={cutoffPct}
              onChange={(e) => {
                setCutoffPct(Number(e.target.value));
                setScenario("Custom Sliders");
              }}
              className="cp-slider"
            />
          </div>
          <div>
            <label className="flex justify-between text-[11px] font-semibold mb-2" style={{ color: "var(--cp-muted)" }}>
              <span>Interest Yield (%)</span>
              <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{yieldPct.toFixed(1)}%</span>
            </label>
            <input
              type="range"
              min={10}
              max={28}
              step={0.5}
              value={yieldPct}
              onChange={(e) => {
                setYieldPct(Number(e.target.value));
                setScenario("Custom Sliders");
              }}
              className="cp-slider"
            />
          </div>
          <div>
            <label className="flex justify-between text-[11px] font-semibold mb-2" style={{ color: "var(--cp-muted)" }}>
              <span>Funding Cost (%)</span>
              <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{cofPct.toFixed(1)}%</span>
            </label>
            <input
              type="range"
              min={4}
              max={14}
              step={0.5}
              value={cofPct}
              onChange={(e) => {
                setCofPct(Number(e.target.value));
                setScenario("Custom Sliders");
              }}
              className="cp-slider"
            />
          </div>
          <div>
            <label className="flex justify-between text-[11px] font-semibold mb-2" style={{ color: "var(--cp-muted)" }}>
              <span>Loss If Default (%)</span>
              <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{lgdPct.toFixed(0)}%</span>
            </label>
            <input
              type="range"
              min={30}
              max={90}
              step={1}
              value={lgdPct}
              onChange={(e) => {
                setLgdPct(Number(e.target.value));
                setScenario("Custom Sliders");
              }}
              className="cp-slider"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
              Processing Cost
            </label>
            <input
              type="number"
              min={0}
              max={10000}
              step={250}
              value={opsCost}
              onChange={(e) => {
                setOpsCost(Math.max(0, Number(e.target.value) || 0));
                setScenario("Custom Sliders");
              }}
              className="w-full rounded-md border px-2.5 py-1.5 text-[12px] font-mono-num outline-none"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            />
          </div>
          <div>
            <label className="flex justify-between text-[11px] font-semibold mb-2" style={{ color: "var(--cp-muted)" }}>
              <span>Credit Line CCF</span>
              <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{ccfPct}%</span>
            </label>
            <input
              type="range"
              min={20}
              max={100}
              step={5}
              value={ccfPct}
              onChange={(e) => {
                setCcfPct(Number(e.target.value));
                setScenario("Custom Sliders");
              }}
              className="cp-slider"
            />
          </div>
        </div>
      </Card>

      {!sim || portfolioLoading ? (
        <LoadingPortfolioBanner label="Loading 46,127 holdout loans for real-time cutoff simulation…" />
      ) : (
        <>
          <KpiStrip
            items={[
              {
                label: "Approved Loans",
                value: fmtPct(sim.current.approvalRatePct, 1),
                sub: `${fmtInt(sim.current.approvedCount)} of ${fmtInt(summary.meta.test_count)} approved`,
                tag: "Volume",
                tone: "neutral",
              },
              {
                label: "Approved Default Rate",
                value: fmtPct(sim.current.approvedBadRatePct, 2),
                sub: `Down from ${fmtPct(summary.meta.test_bad_rate_pct, 2)} unfiltered`,
                tag: "Quality",
                tone: sim.current.approvedBadRatePct <= 5.5 ? "green" : "amber",
              },
              {
                label: "Approved Loan Value",
                value: fmtBillions(sim.current.totalEad, 2),
                sub: "Total exposure at risk",
                tag: eadMode === "contract_aware" ? "Contract-Aware" : "Uniform",
                tone: "neutral",
              },
              {
                label: "Expected Loss",
                value: fmtMillions(sim.current.expectedLoss, 1),
                sub: `Actual defaults loss: ${fmtMillions(sim.current.realizedLossProxy, 1)}`,
                tag: "Provision",
                tone: "amber",
              },
              {
                label: "Net Expected Profit",
                value: fmtMillions(sim.current.netExpectedProfit, 1),
                sub: `Actual backtest: ${fmtMillions(sim.current.realizedNetProfit, 1)}`,
                tag: isNearOpt ? "At Peak" : `Peak ${optX.toFixed(1)}%`,
                tone: profitTone,
              },
            ]}
          />

          {/* Charts */}
          <div className="grid grid-cols-1 xl:grid-cols-[1.2fr_1fr] gap-4 mb-4">
            <Card>
              <CardHeader
                title="Net Profit Across Risk Cutoffs"
                subtitle={`Best Cutoff: ${optX.toFixed(1)}% (green) · Break-Even: ${breakEvenPct.toFixed(1)}% (amber) · Selected: ${cutoffPct.toFixed(1)}% (red)`}
              />
              <div className="h-[305px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={profitChartData} margin={{ top: 12, right: 16, left: -4, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={p.grid} />
                    <XAxis
                      dataKey="cutoff"
                      type="number"
                      domain={[0, 35]}
                      tick={{ fontSize: 11, fill: p.muted }}
                      axisLine={{ stroke: p.border }}
                      tickLine={false}
                      tickFormatter={(v) => `${v}%`}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: p.muted }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `${v}M`}
                    />
                    <Tooltip
                      contentStyle={{ background: p.tooltipBg, border: "none", borderRadius: 8, color: p.tooltipText, fontSize: 12 }}
                      itemStyle={{ color: p.tooltipText }}
                      labelStyle={{ fontWeight: 700, marginBottom: 4, color: p.tooltipText }}
                      labelFormatter={(v) => `Max Risk Cutoff: ${Number(v).toFixed(1)}%`}
                      formatter={(val: number, name: string) => [`${val.toFixed(1)}M`, name]}
                    />
                    <Legend verticalAlign="top" align="left" wrapperStyle={{ fontSize: 11.5, paddingBottom: 6 }} />
                    <Area
                      type="monotone"
                      dataKey="expected"
                      name="Model Expected Profit (M)"
                      stroke={p.primary}
                      strokeWidth={2.5}
                      fill={p.fillArea}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="realized"
                      name="Actual Backtest Profit (M)"
                      stroke={p.green}
                      strokeWidth={2.2}
                      strokeDasharray="4 4"
                      dot={false}
                      isAnimationActive={false}
                    />
                    <ReferenceLine y={0} stroke={p.border} />
                    <ReferenceLine x={optX} stroke={p.green} strokeDasharray="5 4" strokeWidth={1.8} />
                    <ReferenceLine x={breakEvenPct} stroke={p.amber} strokeDasharray="2 3" strokeWidth={1.8} />
                    <ReferenceLine x={nearestCurveX(cutoffPct)} stroke={p.crimson} strokeWidth={2} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Approval Volume vs. Default Rate"
                subtitle="Higher cutoff approves more loans (navy) but raises defaults (red)"
              />
              <div className="h-[305px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={profitChartData} margin={{ top: 12, right: 6, left: -10, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={p.grid} />
                    <XAxis
                      dataKey="cutoff"
                      type="number"
                      domain={[0, 35]}
                      tick={{ fontSize: 11, fill: p.muted }}
                      axisLine={{ stroke: p.border }}
                      tickLine={false}
                      tickFormatter={(v) => `${v}%`}
                    />
                    <YAxis
                      yAxisId="left"
                      tick={{ fontSize: 11, fill: p.muted }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `${v}%`}
                    />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      tick={{ fontSize: 11, fill: p.crimson }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `${v}%`}
                    />
                    <Tooltip
                      contentStyle={{ background: p.tooltipBg, border: "none", borderRadius: 8, color: p.tooltipText, fontSize: 12 }}
                      itemStyle={{ color: p.tooltipText }}
                      labelStyle={{ fontWeight: 700, marginBottom: 4, color: p.tooltipText }}
                      labelFormatter={(v) => `Max Risk Cutoff: ${Number(v).toFixed(1)}%`}
                      formatter={(val: number, name: string) => [`${val.toFixed(2)}%`, name]}
                    />
                    <Legend verticalAlign="top" align="left" wrapperStyle={{ fontSize: 11.5, paddingBottom: 6 }} />
                    <Line
                      yAxisId="left"
                      type="monotone"
                      dataKey="approvalRate"
                      name="Approved %"
                      stroke={p.primary}
                      strokeWidth={2.4}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="badRate"
                      name="Approved Default %"
                      stroke={p.crimson}
                      strokeWidth={2.4}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <ReferenceLine yAxisId="left" x={nearestCurveX(cutoffPct)} stroke={p.secondary} strokeWidth={1.8} strokeOpacity={0.75} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Risk Grade x Decision Table */}
          <Card>
            <CardHeader
              title="Approval Summary by Risk Grade"
              subtitle="Grade A (safest) to Grade E (riskiest) at selected cutoff"
            />
            <div className="overflow-x-auto rounded-lg border" style={{ borderColor: "var(--cp-border)" }}>
              <table className="w-full text-[12px]">
                <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                  <tr>
                    <th className="text-left font-semibold px-3 py-2">Risk Grade</th>
                    <th className="text-left font-semibold px-2.5 py-2">Decision</th>
                    <th className="text-right font-semibold px-2.5 py-2">Loans</th>
                    <th className="text-left font-semibold px-2.5 py-2">Predicted Risk</th>
                    <th className="text-right font-semibold px-2.5 py-2">Actual Default</th>
                    <th className="text-right font-semibold px-2.5 py-2">Loan Value (M)</th>
                    <th className="text-right font-semibold px-3 py-2">Expected Loss (M)</th>
                  </tr>
                </thead>
                <tbody>
                  {sim.gradeSummary.map((row) => (
                    <tr
                      key={`${row.riskGrade}-${row.decision}`}
                      className="border-t"
                      style={{ borderColor: "var(--cp-border)" }}
                    >
                      <td className="px-3 py-2 font-semibold whitespace-nowrap">
                        <Badge tone={gradeTone(row.riskGrade)}>{row.riskGrade}</Badge>
                      </td>
                      <td className="px-2.5 py-2">
                        <Badge tone={row.decision === "APPROVE" ? "green" : "red"}>
                          {row.decision}
                        </Badge>
                      </td>
                      <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(row.loans)}</td>
                      <td className="px-2.5 py-2">
                        <ProgressCell
                          value={row.meanPdPct}
                          max={40}
                          label={fmtPct(row.meanPdPct, 2)}
                          tone={row.meanPdPct >= 14 ? "red" : row.meanPdPct >= 8 ? "amber" : "green"}
                        />
                      </td>
                      <td className="text-right px-2.5 py-2 font-mono-num">{fmtPct(row.actualBadPct, 2)}</td>
                      <td className="text-right px-2.5 py-2 font-mono-num">{row.loanValueM.toFixed(1)}</td>
                      <td className="text-right px-3 py-2 font-mono-num">{row.expectedLossM.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}

      <Accordion title="Quick Guide: How Profit Math Works">
        <ul className="list-disc pl-5 space-y-1">
          <li>
            <strong>Net Profit:</strong> (Interest Earned − Funding Cost) on Repaid Loans minus Loss on Defaulted Loans minus Processing Cost.
          </li>
          <li>
            <strong>Break-Even Limit:</strong> Beyond this risk level, default losses exceed interest profit—so approving lowers total profit.
          </li>
          <li>
            <strong>Model vs. Actual Lines:</strong> Dotted green line uses real observed defaults (<code className="font-mono-num">TARGET</code>), confirming the profit peak is genuine.
          </li>
        </ul>
      </Accordion>
    </div>
  );
}
