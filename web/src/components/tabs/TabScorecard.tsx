"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  buildIdIndexMap,
  FLAG_EWS_ANY,
  FLAG_IS_REVOLVING,
  FLAG_IS_THIN,
  getCustomerAt,
  triggerNames,
} from "@/lib/flags";
import { fmtInt, fmtPct, gradeTone } from "@/lib/format";
import type { CustomerRecord, PortfolioData, SummaryData } from "@/lib/types";
import {
  Badge,
  Card,
  CardHeader,
  DecisionBanner,
  getChartPalette,
  LoadingPortfolioBanner,
  PortfolioErrorCard,
} from "../ui";
import { CrossSellPanel } from "./scorecard/CrossSellPanel";
import { CustomScenarioPanel, type CustomScenarioState } from "./scorecard/CustomScenarioPanel";

type LookupMode = "prime" | "thin" | "flagged" | "search" | "custom";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

interface LiveScoreResponse {
  pd_calibrated: number;
  risk_grade: string;
  top_reasons: [string, string, string];
  top_shaps: [number, number, number];
  is_thin_file: boolean;
  ews_flags: {
    r1: boolean;
    r2: boolean;
    r3: boolean;
    r4: boolean;
    any: boolean;
    count: number;
  };
  feature_coverage: {
    provided: number;
    total: number;
    ext_source_missing_count: number;
  };
  source: string;
}

const INITIAL_CUSTOM: CustomScenarioState = {
  contractType: "Cash loans",
  incomeType: "Working",
  occupation: "",
  income: 150000,
  credit: 450000,
  annuity: 24000,
  goodsPrice: 450000,
  age: 34,
  empYears: 5.0,
  isEmployedSentinel: false,
  hasBureau: true,
  ext1: null,
  ext2: 0.52,
  ext3: null,
  burOverdue: 0,
  burRecent6m: 0,
  burActiveRatio: 35,
  hasInst: true,
  instDpd6m: 0,
  instLate6m: 0,
  instUnderpaid12m: 0,
  hasCard: false,
  ccUtil: 40,
  ccSpike: 5,
  ccAtm: 0,
};

export function TabScorecard({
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

  const [lookupMode, setLookupMode] = useState<LookupMode>("prime");
  const [selectedId, setSelectedId] = useState<number>(summary.meta.default_sk_id);
  const [searchInput, setSearchInput] = useState<string>(String(summary.meta.default_sk_id));
  const [custom, setCustom] = useState<CustomScenarioState>(INITIAL_CUSTOM);

  const [liveScore, setLiveScore] = useState<LiveScoreResponse | null>(null);
  const [liveScoring, setLiveScoring] = useState<boolean>(false);
  const [liveError, setLiveError] = useState<string | null>(null);

  const updateCustom = (patch: Partial<CustomScenarioState>) => {
    setCustom((prev) => ({ ...prev, ...patch }));
    // Clear stale score immediately so new inputs are never paired with an old PD/SHAP payload.
    if (API_BASE_URL) {
      setLiveScore(null);
      setLiveError(null);
    }
  };

  useEffect(() => {
    if (lookupMode !== "custom" || !API_BASE_URL) {
      setLiveScore(null);
      setLiveScoring(false);
      setLiveError(null);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLiveScoring(true);
      setLiveError(null);
      fetch(`${API_BASE_URL}/score`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          NAME_CONTRACT_TYPE: custom.contractType,
          NAME_INCOME_TYPE: custom.incomeType,
          OCCUPATION_TYPE: custom.occupation || null,
          AMT_INCOME_TOTAL: custom.income,
          AMT_CREDIT: custom.credit,
          AMT_ANNUITY: custom.annuity,
          AMT_GOODS_PRICE: custom.goodsPrice,
          age_years: custom.age,
          employed_years_clean: custom.isEmployedSentinel ? null : custom.empYears,
          is_employed_sentinel: custom.isEmployedSentinel ? 1 : 0,
          has_bureau_record: custom.hasBureau ? 1 : 0,
          ext_source_1: custom.ext1,
          ext_source_2: custom.ext2,
          ext_source_3: custom.ext3,
          bureau_total_overdue: custom.hasBureau ? custom.burOverdue : null,
          bureau_recent_loans_6m: custom.hasBureau ? custom.burRecent6m : null,
          bureau_active_debt_ratio: custom.hasBureau ? custom.burActiveRatio / 100 : null,
          has_installment_history: custom.hasInst ? 1 : 0,
          inst_max_dpd_6m: custom.hasInst ? custom.instDpd6m : null,
          inst_late_count_6m: custom.hasInst ? custom.instLate6m : null,
          inst_underpaid_count_12m: custom.hasInst ? custom.instUnderpaid12m : null,
          has_card_history: custom.hasCard ? 1 : 0,
          cc_util_last_3m_max: custom.hasCard ? custom.ccUtil / 100 : null,
          cc_util_spike_60d: custom.hasCard ? custom.ccSpike / 100 : null,
          cc_atm_draw_ratio_3m: custom.hasCard ? custom.ccAtm / 100 : null,
        }),
      })
        .then(async (res) => {
          if (!res.ok) {
            throw new Error(`API HTTP ${res.status}`);
          }
          return (await res.json()) as LiveScoreResponse;
        })
        .then((data) => {
          if (!controller.signal.aborted) {
            setLiveScore(data);
            setLiveScoring(false);
          }
        })
        .catch((err) => {
          if (!controller.signal.aborted) {
            setLiveScore(null);
            setLiveScoring(false);
            setLiveError(err instanceof Error ? err.message : "Live API request failed");
          }
        });
    }, 300);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [lookupMode, custom]);

  const idIndexMap = useMemo(() => (portfolio ? buildIdIndexMap(portfolio) : null), [portfolio]);

  const handleModeChange = (next: LookupMode) => {
    setLookupMode(next);
    if (!portfolio) return;
    if (next === "prime" && portfolio.presets.prime.length > 0) setSelectedId(portfolio.presets.prime[0]);
    if (next === "thin" && portfolio.presets.thin.length > 0) setSelectedId(portfolio.presets.thin[0]);
    if (next === "flagged" && portfolio.presets.flagged.length > 0) setSelectedId(portfolio.presets.flagged[0]);
  };

  const { customer, scoreSource, notFoundNotice, isFallbackMatch } = useMemo((): {
    customer: CustomerRecord | null;
    scoreSource: string;
    notFoundNotice: string | null;
    isFallbackMatch: boolean;
  } => {
    if (!portfolio || !idIndexMap) {
      return { customer: null, scoreSource: "", notFoundNotice: null, isFallbackMatch: false };
    }

    if (lookupMode === "custom") {
      if (liveScore) {
        const extVals = [custom.ext1, custom.ext2, custom.ext3].filter((v): v is number => v !== null);
        const rec: CustomerRecord = {
          index: -1,
          id: 0,
          target: -1,
          contractType: custom.contractType,
          incomeType: custom.incomeType,
          riskGrade: liveScore.risk_grade,
          income: custom.income,
          credit: custom.credit,
          dti: custom.annuity / Math.max(custom.income, 1),
          ext2: custom.ext2,
          overdue: custom.hasBureau ? custom.burOverdue : null,
          ccUtil: custom.hasCard ? custom.ccUtil / 100 : null,
          dpd6m: custom.hasInst ? custom.instDpd6m : null,
          pd: liveScore.pd_calibrated,
          pdLr: null,
          hasBureau: custom.hasBureau,
          hasCard: custom.hasCard,
          hasInst: custom.hasInst,
          isThinFile: liveScore.is_thin_file,
          r1: liveScore.ews_flags.r1,
          r2: liveScore.ews_flags.r2,
          r3: liveScore.ews_flags.r3,
          r4: liveScore.ews_flags.r4,
          ewsAny: liveScore.ews_flags.any,
          ewsCount: liveScore.ews_flags.count,
          reasons: liveScore.top_reasons,
          shaps: liveScore.top_shaps,
        };
        if (extVals.length === 0) rec.ext2 = null;
        return {
          customer: rec,
          scoreSource: liveScore.source,
          notFoundNotice: null,
          isFallbackMatch: false,
        };
      }

      // Exact EWS rules matching src/features/woe_iv_and_ews.py for fallback matching.
      const r1 =
        custom.hasBureau &&
        (custom.burOverdue > 0 || (custom.burRecent6m >= 3 && custom.burActiveRatio / 100 > 0.7));
      const r2 =
        custom.hasInst &&
        (custom.instDpd6m > 30 || (custom.instLate6m >= 2 && custom.instUnderpaid12m >= 1));
      const r3 = custom.hasCard && custom.ccUtil / 100 > 0.85 && custom.ccSpike / 100 > 0.25;
      const r4 = custom.hasCard && custom.ccAtm / 100 > 0.3;
      const anyFlag = r1 || r2 || r3 || r4;

      const extMissingCount = [custom.ext1, custom.ext2, custom.ext3].filter((v) => v === null).length;
      const isThin = extMissingCount >= 2 && !custom.hasBureau;

      const targetDti = custom.annuity / Math.max(custom.income, 1);
      const targetExt = custom.ext2 ?? 0.5;
      const targetRev = custom.contractType === "Revolving loans";
      const targetOvd = custom.hasBureau ? custom.burOverdue : 0;
      const targetCc = custom.hasCard ? custom.ccUtil / 100 : 0;
      const targetDpd = custom.hasInst ? custom.instDpd6m : 0;

      const c = portfolio.cols;
      let bestIdx = -1;
      let bestDist = Infinity;

      const pass = (matchThin: boolean, matchFlag: boolean) => {
        for (let i = 0; i < portfolio.n; i++) {
          const f = c.flags[i];
          if (matchThin && ((f & FLAG_IS_THIN) !== 0) !== isThin) continue;
          if (matchFlag && ((f & FLAG_EWS_ANY) !== 0) !== anyFlag) continue;

          const dtiDist = Math.abs((c.dti[i] ?? 0.16) - targetDti) * 4.0;
          const extDist = Math.abs((c.ext2[i] ?? 0.5) - targetExt) * 3.0;
          const credDist = Math.abs(c.credit[i] - custom.credit) / 500000.0;
          const ovdDist = Math.abs((c.overdue[i] ?? 0) - targetOvd) / 50000.0;
          const ccDist = Math.abs((c.ccUtil[i] ?? 0) - targetCc) * 1.2;
          const dpdDist = Math.abs((c.dpd6m[i] ?? 0) - targetDpd) / 30.0;
          const typeDist = ((f & FLAG_IS_REVOLVING) !== 0) === targetRev ? 0 : 0.4;

          const dist = dtiDist + extDist + credDist + ovdDist + ccDist + dpdDist + typeDist;
          if (dist < bestDist) {
            bestDist = dist;
            bestIdx = i;
          }
        }
      };

      pass(true, true);
      if (bestIdx === -1) pass(false, true);
      if (bestIdx === -1) pass(false, false);

      const rec = getCustomerAt(portfolio, Math.max(bestIdx, 0));
      return {
        customer: rec,
        scoreSource: `Fallback Match (ID ${rec.id})`,
        notFoundNotice: null,
        isFallbackMatch: true,
      };
    }

    const queryId = lookupMode === "search" ? Number.parseInt(searchInput.trim(), 10) : selectedId;
    const foundIdx = Number.isFinite(queryId) ? idIndexMap.get(queryId) : undefined;
    if (foundIdx === undefined) {
      const fallbackIdx = idIndexMap.get(portfolio.presets.prime[0] ?? portfolio.cols.id[0]) ?? 0;
      const fallbackRec = getCustomerAt(portfolio, fallbackIdx);
      return {
        customer: fallbackRec,
        scoreSource: fallbackRec.target === 1 ? "Defaulted" : "Repaid On Time",
        notFoundNotice:
          lookupMode === "search" && Number.isFinite(queryId)
            ? `Customer ${queryId} is not in the holdout test split. Showing holdout customer ${fallbackRec.id}.`
            : null,
        isFallbackMatch: false,
      };
    }
    const rec = getCustomerAt(portfolio, foundIdx);
    return {
      customer: rec,
      scoreSource: rec.target === 1 ? "Defaulted" : "Repaid On Time",
      notFoundNotice: null,
      isFallbackMatch: false,
    };
  }, [portfolio, idIndexMap, lookupMode, selectedId, searchInput, custom, liveScore]);

  if (portfolioError) {
    return <PortfolioErrorCard error={portfolioError} />;
  }
  if (!portfolio || portfolioLoading || !customer) {
    return <LoadingPortfolioBanner label="Loading 46,127 holdout loans for customer lookup..." />;
  }

  const presetOptions =
    lookupMode === "prime"
      ? portfolio.presets.prime
      : lookupMode === "thin"
        ? portfolio.presets.thin
        : lookupMode === "flagged"
          ? portfolio.presets.flagged
          : [];

  const waitingForLive = lookupMode === "custom" && Boolean(API_BASE_URL) && liveScoring && !liveScore;

  const decisionTone: "green" | "amber" | "red" =
    customer.pd <= 0.08 ? "green" : customer.pd <= 0.14 ? "amber" : "red";
  const decisionTxt =
    customer.pd <= 0.08
      ? "LOW RISK: STANDARD APPROVE"
      : customer.pd <= 0.14
        ? "BORDERLINE: MANUAL REVIEW"
        : "HIGH RISK: DECLINE";

  const shapChartData = [
    { name: customer.reasons[2], val: customer.shaps[2] },
    { name: customer.reasons[1], val: customer.shaps[1] },
    { name: customer.reasons[0], val: customer.shaps[0] },
  ];

  return (
    <div className="cp-fade-in">
      <Card className="mb-4">
        <div className="grid grid-cols-1 md:grid-cols-[1.2fr_1fr] gap-3 items-end">
          <div>
            <label htmlFor="sc-mode" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Lookup Mode
            </label>
            <select
              id="sc-mode"
              value={lookupMode}
              onChange={(e) => handleModeChange(e.target.value as LookupMode)}
              className="w-full rounded-md border px-2.5 py-2 text-[12.5px] font-medium outline-none cursor-pointer"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              <option value="prime">Prime Holdout Cohort (Top 100)</option>
              <option value="thin">Thin-File Holdout Cohort (Top 100)</option>
              <option value="flagged">Multi-Flagged High-Risk Cohort (Top 100)</option>
              <option value="search">Search Holdout Customer ID</option>
              <option value="custom">
                {API_BASE_URL ? "Custom Scenario (Live LightGBM + SHAP API)" : "Custom Scenario (Holdout Match)"}
              </option>
            </select>
          </div>
          <div>
            {lookupMode === "custom" ? (
              <div className="text-[12px] py-2" style={{ color: "var(--cp-muted)" }}>
                {API_BASE_URL
                  ? liveScoring
                    ? "Calling live LightGBM + SHAP API..."
                    : liveScore
                      ? `Live API scored ${liveScore.feature_coverage.provided}/${liveScore.feature_coverage.total} features (${liveScore.feature_coverage.ext_source_missing_count} external scores null).`
                      : "Waiting for live scoring response."
                  : "Using closest holdout match across DTI, bureau score, credit, overdue, card util, DPD, and loan type."}
              </div>
            ) : lookupMode === "search" ? (
              <div>
                <label htmlFor="sc-search" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
                  Holdout SK_ID_CURR ({summary.meta.sk_id_min} to {summary.meta.sk_id_max})
                </label>
                <input
                  id="sc-search"
                  type="number"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="e.g. 100011"
                  className="w-full rounded-md border px-2.5 py-2 text-[12.5px] font-mono-num outline-none"
                  style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
                />
              </div>
            ) : (
              <div>
                <label htmlFor="sc-preset" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
                  Select Customer ID
                </label>
                <select
                  id="sc-preset"
                  value={selectedId}
                  onChange={(e) => setSelectedId(Number(e.target.value))}
                  className="w-full rounded-md border px-2.5 py-2 text-[12.5px] font-mono-num outline-none cursor-pointer"
                  style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
                >
                  {presetOptions.map((id) => (
                    <option key={id} value={id}>
                      {id}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>
        </div>

        {notFoundNotice && (
          <div
            className="mt-3 rounded-md border px-3 py-2 text-[12px]"
            style={{ background: "var(--cp-amber-bg)", borderColor: "var(--cp-amber-border)", color: "var(--cp-amber)" }}
          >
            {notFoundNotice}
          </div>
        )}

        {lookupMode === "custom" && API_BASE_URL && liveError && (
          <div
            className="mt-3 rounded-md border px-3 py-2 text-[12px]"
            style={{ background: "var(--cp-amber-bg)", borderColor: "var(--cp-amber-border)", color: "var(--cp-amber)" }}
          >
            Live scoring API unavailable ({liveError}). Render free tier may be waking up (~30-50s). Showing closest real holdout match as fallback.
          </div>
        )}
      </Card>

      {lookupMode === "custom" && (
        <CustomScenarioPanel state={custom} onChange={updateCustom} hasLiveApi={Boolean(API_BASE_URL)} />
      )}

      <div className="grid grid-cols-1 xl:grid-cols-[1.05fr_1fr] gap-4">
        <Card className={waitingForLive ? "opacity-60 transition-opacity" : "transition-opacity"}>
          <CardHeader
            title="Customer Risk Scorecard"
            subtitle="Calibrated PD, data coverage flags, and top 3 SHAP log-odds drivers"
            right={
              waitingForLive ? (
                <Badge tone="amber">Updating live score...</Badge>
              ) : isFallbackMatch && API_BASE_URL ? (
                <Badge tone="amber">Fallback Match</Badge>
              ) : undefined
            }
          />

          <DecisionBanner
            tone={decisionTone}
            eyebrow={`UNDERWRITING VIEW | ${lookupMode === "custom" && !isFallbackMatch ? "CUSTOM INPUT" : `ID ${customer.id}`}`}
            title={decisionTxt}
            right={
              <>
                <Badge tone={gradeTone(customer.riskGrade)}>{customer.riskGrade}</Badge>
                <Badge
                  tone={
                    lookupMode === "custom"
                      ? isFallbackMatch
                        ? "amber"
                        : "green"
                      : customer.target === 1
                        ? "red"
                        : "green"
                  }
                >
                  {scoreSource}
                </Badge>
              </>
            }
          />

          <div
            className="grid grid-cols-3 gap-2 rounded-lg border px-3.5 py-2.5 mb-3"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)" }}
          >
            <div>
              <div className="text-[11px]" style={{ color: "var(--cp-muted)" }}>Calibrated PD</div>
              <div className="font-mono-num text-[18px] font-bold">{fmtPct(customer.pd * 100, 2)}</div>
            </div>
            <div>
              <div className="text-[11px]" style={{ color: "var(--cp-muted)" }}>Baseline LogReg</div>
              <div className="font-mono-num text-[18px] font-bold" style={{ color: "var(--cp-slate)" }}>
                {customer.pdLr !== null ? fmtPct(customer.pdLr * 100, 2) : "N/A"}
              </div>
            </div>
            <div>
              <div className="text-[11px]" style={{ color: "var(--cp-muted)" }}>Loan Amount (units)</div>
              <div className="font-mono-num text-[18px] font-bold">{fmtInt(customer.credit)}</div>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 mb-3">
            <Badge tone="neutral">Bureau: {customer.hasBureau ? "Yes" : "No"}</Badge>
            <Badge tone="neutral">Card: {customer.hasCard ? "Yes" : "No"}</Badge>
            <Badge tone="neutral">EMIs: {customer.hasInst ? "Yes" : "No"}</Badge>
            <Badge tone={customer.isThinFile ? "amber" : "green"}>
              {customer.isThinFile ? "Thin-File" : "Thick-File"}
            </Badge>
          </div>

          <div className="overflow-x-auto rounded-lg border mb-4" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <tbody>
                {[
                  ["Contract & Income", `${customer.contractType} | ${customer.incomeType}`],
                  ["Income & DTI", `${fmtInt(customer.income)} | ${customer.dti !== null ? fmtPct(customer.dti * 100, 1) : "N/A"}`],
                  ["Ext Score 2 & Overdue", `${customer.ext2 !== null ? customer.ext2.toFixed(2) : "Missing"} | ${customer.overdue !== null ? fmtInt(customer.overdue) : "No Bureau"}`],
                  ["Card Util & Max DPD (6m)", `${customer.ccUtil !== null ? fmtPct(customer.ccUtil * 100, 0) : "No Card"} | ${customer.dpd6m !== null ? `${customer.dpd6m}d` : "No EMI"}`],
                  ["EWS Alerts", triggerNames(customer)],
                ].map(([label, val], idx) => (
                  <tr key={label} className={idx > 0 ? "border-t" : ""} style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-medium whitespace-nowrap" style={{ color: "var(--cp-muted)", width: "42%" }}>
                      {label}
                    </td>
                    <td className="px-3 py-2 font-semibold">{val}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <CardHeader
            title="Top 3 SHAP Risk Drivers"
            subtitle="Positive log-odds (red) push PD up; negative (green) push PD down"
          />
          <div className="h-[195px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={shapChartData} layout="vertical" margin={{ top: 4, right: 20, left: 6, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke={p.grid} />
                <XAxis
                  type="number"
                  tick={{ fontSize: 10.5, fill: p.muted }}
                  axisLine={{ stroke: p.border }}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={185}
                  tick={{ fontSize: 10.5, fill: p.text }}
                  axisLine={false}
                  tickLine={false}
                />
                <ReferenceLine x={0} stroke={p.muted} />
                <Tooltip
                  contentStyle={{ background: p.tooltipBg, border: "none", borderRadius: 8, color: p.tooltipText, fontSize: 12 }}
                  itemStyle={{ color: p.tooltipText }}
                  labelStyle={{ fontWeight: 700, color: p.tooltipText }}
                  formatter={(v: number) => [v.toFixed(4), "SHAP (log-odds)"]}
                />
                <Bar dataKey="val" radius={[0, 4, 4, 0]} maxBarSize={24}>
                  {shapChartData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.val > 0 ? p.crimson : p.green} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <CrossSellPanel portfolio={portfolio} customer={customer} />
      </div>
    </div>
  );
}
