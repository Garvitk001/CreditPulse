"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Download } from "lucide-react";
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
  FLAG_HAS_CARD,
  FLAG_HAS_INST,
  FLAG_IS_THIN,
  getCustomerAt,
  isDeterministicTreatment,
  triggerNames,
} from "@/lib/flags";
import { downloadCsv, fmtInt, fmtPct, gradeTone } from "@/lib/format";
import type { CustomerRecord, PortfolioData, SummaryData } from "@/lib/types";
import {
  Accordion,
  Badge,
  Card,
  CardHeader,
  DecisionBanner,
  getChartPalette,
  LoadingPortfolioBanner,
} from "../ui";

type LookupMode = "prime" | "thin" | "flagged" | "search" | "custom";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

interface LiveScoreResponse {
  pd_calibrated: number;
  risk_grade: string;
  top_reasons: [string, string, string];
  top_shaps: [number, number, number];
  ews_flags: {
    r1: boolean;
    r2: boolean;
    r3: boolean;
    r4: boolean;
    any: boolean;
    count: number;
  };
  source: string;
}

export function TabScorecard({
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

  const [lookupMode, setLookupMode] = useState<LookupMode>("prime");
  const [selectedId, setSelectedId] = useState<number>(summary.meta.default_sk_id);
  const [searchInput, setSearchInput] = useState<string>(String(summary.meta.default_sk_id));

  // Custom scenario inputs (matching tab_scorecard.py)
  const [csContract, setCsContract] = useState<"Cash loans" | "Revolving loans">("Cash loans");
  const [csIncome, setCsIncome] = useState<number>(150000);
  const [csCredit, setCsCredit] = useState<number>(450000);
  const [csAnnuity, setCsAnnuity] = useState<number>(24000);
  const [csHasBureau, setCsHasBureau] = useState<boolean>(true);
  const [csExt2, setCsExt2] = useState<number>(0.52);
  const [csEmpYears, setCsEmpYears] = useState<number>(5.0);
  const [csAge, setCsAge] = useState<number>(34);
  const [csBurOverdue, setCsBurOverdue] = useState<number>(0);
  const [csBurRecent6m, setCsBurRecent6m] = useState<number>(0);
  const [csBurActiveRatio, setCsBurActiveRatio] = useState<number>(35);
  const [csInstDpd6m, setCsInstDpd6m] = useState<number>(0);
  const [csHasInst, setCsHasInst] = useState<boolean>(true);
  const [csHasCard, setCsHasCard] = useState<boolean>(false);
  const [csCcUtil, setCsCcUtil] = useState<number>(40);
  const [csCcSpike, setCsCcSpike] = useState<number>(5);
  const [csCcAtm, setCsCcAtm] = useState<number>(0);

  // Cross-sell controls
  const [maxXsPd, setMaxXsPd] = useState<number>(6.0);
  const [xsSpreadPct, setXsSpreadPct] = useState<number>(10.0);
  const [xsLgdPct, setXsLgdPct] = useState<number>(70.0);
  const [xsOpsCost, setXsOpsCost] = useState<number>(1500);
  const [requireEtb, setRequireEtb] = useState<boolean>(true);
  const [excludeThin, setExcludeThin] = useState<boolean>(true);

  const [liveScore, setLiveScore] = useState<LiveScoreResponse | null>(null);
  const [liveScoring, setLiveScoring] = useState<boolean>(false);

  // Call live LightGBM + SHAP FastAPI backend when NEXT_PUBLIC_API_URL is configured
  useEffect(() => {
    if (lookupMode !== "custom" || !API_BASE_URL) {
      setLiveScore(null);
      setLiveScoring(false);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLiveScoring(true);
      fetch(`${API_BASE_URL}/score`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          NAME_CONTRACT_TYPE: csContract,
          AMT_INCOME_TOTAL: csIncome,
          AMT_CREDIT: csCredit,
          AMT_ANNUITY: csAnnuity,
          age_years: csAge,
          employed_years_clean: csEmpYears > 0 ? csEmpYears : null,
          has_bureau_record: csHasBureau ? 1 : 0,
          ext_source_2: csHasBureau ? csExt2 : null,
          bureau_total_overdue: csHasBureau ? csBurOverdue : null,
          bureau_recent_loans_6m: csHasBureau ? csBurRecent6m : null,
          bureau_active_debt_ratio: csHasBureau ? csBurActiveRatio / 100 : null,
          has_installment_history: csHasInst ? 1 : 0,
          inst_max_dpd_6m: csHasInst ? csInstDpd6m : null,
          has_card_history: csHasCard ? 1 : 0,
          cc_util_last_3m_max: csHasCard ? csCcUtil / 100 : null,
          cc_util_spike_60d: csHasCard ? csCcSpike / 100 : null,
          cc_atm_draw_ratio_3m: csHasCard ? csCcAtm / 100 : null,
        }),
      })
        .then((res) => (res.ok ? (res.json() as Promise<LiveScoreResponse>) : null))
        .then((data) => {
          if (!controller.signal.aborted) {
            setLiveScore(data);
            setLiveScoring(false);
          }
        })
        .catch(() => {
          if (!controller.signal.aborted) {
            setLiveScore(null);
            setLiveScoring(false);
          }
        });
    }, 300);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [
    lookupMode,
    csContract,
    csIncome,
    csCredit,
    csAnnuity,
    csAge,
    csEmpYears,
    csHasBureau,
    csExt2,
    csBurOverdue,
    csBurRecent6m,
    csBurActiveRatio,
    csHasInst,
    csInstDpd6m,
    csHasCard,
    csCcUtil,
    csCcSpike,
    csCcAtm,
  ]);

  const idIndexMap = useMemo(() => (portfolio ? buildIdIndexMap(portfolio) : null), [portfolio]);

  const handleModeChange = (next: LookupMode) => {
    setLookupMode(next);
    if (!portfolio) return;
    if (next === "prime" && portfolio.presets.prime.length > 0) setSelectedId(portfolio.presets.prime[0]);
    if (next === "thin" && portfolio.presets.thin.length > 0) setSelectedId(portfolio.presets.thin[0]);
    if (next === "flagged" && portfolio.presets.flagged.length > 0) setSelectedId(portfolio.presets.flagged[0]);
  };

  // Evaluate active customer (or closest real match in Custom mode)
  const { customer, scoreSource, notFoundNotice } = useMemo((): {
    customer: CustomerRecord | null;
    scoreSource: string;
    notFoundNotice: string | null;
  } => {
    if (!portfolio || !idIndexMap) return { customer: null, scoreSource: "", notFoundNotice: null };

    if (lookupMode === "custom") {
      if (liveScore) {
        const rec: CustomerRecord = {
          index: -1,
          id: 999999,
          target: -1,
          contractType: csContract,
          incomeType: "Working",
          riskGrade: liveScore.risk_grade,
          income: csIncome,
          credit: csCredit,
          dti: csAnnuity / Math.max(csIncome, 1),
          ext2: csHasBureau ? csExt2 : null,
          overdue: csHasBureau ? csBurOverdue : null,
          ccUtil: csHasCard ? csCcUtil / 100 : null,
          dpd6m: csHasInst ? csInstDpd6m : null,
          pd: liveScore.pd_calibrated,
          pdLr: null,
          hasBureau: csHasBureau,
          hasCard: csHasCard,
          hasInst: csHasInst,
          isThinFile: !csHasBureau,
          r1: liveScore.ews_flags.r1,
          r2: liveScore.ews_flags.r2,
          r3: liveScore.ews_flags.r3,
          r4: liveScore.ews_flags.r4,
          ewsAny: liveScore.ews_flags.any,
          ewsCount: liveScore.ews_flags.count,
          reasons: liveScore.top_reasons,
          shaps: liveScore.top_shaps,
        };
        return {
          customer: rec,
          scoreSource: liveScoring ? "Scoring live…" : liveScore.source,
          notFoundNotice: null,
        };
      }

      const r1 = csHasBureau && (csBurOverdue > 0 || (csBurRecent6m >= 3 && csBurActiveRatio / 100 > 0.7));
      const r2 = csHasInst && csInstDpd6m > 30;
      const r3 = csHasCard && csCcUtil / 100 > 0.85 && csCcSpike / 100 > 0.25;
      const r4 = csHasCard && csCcAtm / 100 > 0.3;
      const anyFlag = r1 || r2 || r3 || r4;
      const isThin = !csHasBureau;
      const targetDti = csAnnuity / Math.max(csIncome, 1);
      const targetExt = csHasBureau ? csExt2 : 0.5;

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
          const credDist = Math.abs(c.credit[i] - csCredit) / 500000.0;
          const dist = dtiDist + extDist + credDist;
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
        scoreSource: `Closest Real Match (ID ${rec.id})`,
        notFoundNotice: null,
      };
    }

    const queryId =
      lookupMode === "search"
        ? Number.parseInt(searchInput.trim(), 10)
        : selectedId;
    const foundIdx = Number.isFinite(queryId) ? idIndexMap.get(queryId) : undefined;
    if (foundIdx === undefined) {
      // Pick preset list head or default
      const fallbackIdx = idIndexMap.get(portfolio.presets.prime[0] ?? portfolio.cols.id[0]) ?? 0;
      const fallbackRec = getCustomerAt(portfolio, fallbackIdx);
      return {
        customer: fallbackRec,
        scoreSource: fallbackRec.target === 1 ? "Defaulted" : "Repaid On Time",
        notFoundNotice:
          lookupMode === "search" && Number.isFinite(queryId)
            ? `Customer ${queryId} is in the training set or not found. Showing holdout customer ${fallbackRec.id} instead.`
            : null,
      };
    }
    const rec = getCustomerAt(portfolio, foundIdx);
    return {
      customer: rec,
      scoreSource: rec.target === 1 ? "Defaulted" : "Repaid On Time",
      notFoundNotice: null,
    };
  }, [
    portfolio,
    idIndexMap,
    lookupMode,
    selectedId,
    searchInput,
    csHasBureau,
    csBurOverdue,
    csBurRecent6m,
    csBurActiveRatio,
    csHasInst,
    csInstDpd6m,
    csHasCard,
    csCcUtil,
    csCcSpike,
    csCcAtm,
    csAnnuity,
    csIncome,
    csExt2,
    csCredit,
    csContract,
    liveScore,
    liveScoring,
  ]);

  // Eligible cross-sell pool (80/20 deterministic hash across all 46,127 holdout loans)
  const poolStats = useMemo(() => {
    if (!portfolio) return null;
    const c = portfolio.cols;
    const pdMax = maxXsPd / 100.0;
    const spread = xsSpreadPct / 100.0;
    const lgd = xsLgdPct / 100.0;

    const poolIndices: number[] = [];
    const poolArms: boolean[] = [];
    let nTreat = 0;
    let sumPd = 0;
    let sumBad = 0;
    let totalTreatEad = 0;
    let totalTreatProfit = 0;

    for (let i = 0; i < portfolio.n; i++) {
      const f = c.flags[i];
      if (c.pd[i] > pdMax) continue;
      if ((f & FLAG_EWS_ANY) !== 0) continue;
      if (requireEtb && (f & FLAG_HAS_INST) === 0 && (f & FLAG_HAS_CARD) === 0) continue;
      if (excludeThin && (f & FLAG_IS_THIN) !== 0) continue;

      const treat = isDeterministicTreatment(c.id[i], 80);
      poolIndices.push(i);
      poolArms.push(treat);
      sumPd += c.pd[i];
      sumBad += (f & 512) !== 0 ? 1 : 0; // bit 9 = TARGET

      if (treat) {
        nTreat += 1;
        const ticket = Math.min(c.credit[i], 2.5 * c.income[i]);
        totalTreatEad += ticket;
        totalTreatProfit += (1.0 - c.pd[i]) * spread * ticket - c.pd[i] * lgd * ticket - xsOpsCost;
      }
    }

    const nPool = poolIndices.length;
    return {
      poolIndices,
      poolArms,
      nPool,
      nTreat,
      nCtrl: nPool - nTreat,
      meanPdPct: nPool > 0 ? (100 * sumPd) / nPool : 0,
      obsBadPct: nPool > 0 ? (100 * sumBad) / nPool : 0,
      scenarios: [3, 5, 8].map((convPct) => {
        const rate = convPct / 100;
        return {
          takeUp: `${convPct}%`,
          newLoans: Math.round(nTreat * rate),
          loanValueM: (totalTreatEad * rate) / 1e6,
          expectedProfitM: (totalTreatProfit * rate) / 1e6,
        };
      }),
    };
  }, [portfolio, maxXsPd, xsSpreadPct, xsLgdPct, xsOpsCost, requireEtb, excludeThin]);

  const handleDownloadCampaign = () => {
    if (!portfolio || !poolStats || poolStats.nPool === 0) return;
    const c = portfolio.cols;
    const d = portfolio.dict;
    const headers = [
      "SK_ID_CURR",
      "pd_calibrated",
      "risk_grade",
      "AMT_CREDIT",
      "AMT_INCOME_TOTAL",
      "offer_ticket_mu",
      "campaign_arm",
    ];
    const rows = poolStats.poolIndices.map((idx, pos) => [
      c.id[idx],
      c.pd[idx],
      d.riskGrades[c.grade[idx]],
      c.credit[idx],
      c.income[idx],
      Math.min(c.credit[idx], 2.5 * c.income[idx]),
      poolStats.poolArms[pos] ? "Treatment_80pct" : "Control_20pct",
    ]);
    downloadCsv("creditpulse_cross_sell_80_20_cohort.csv", headers, rows);
  };

  if (!portfolio || portfolioLoading || !customer || !poolStats) {
    return <LoadingPortfolioBanner label="Loading 46,127 holdout loans for customer lookup & 80/20 campaign sizing…" />;
  }

  const presetOptions =
    lookupMode === "prime"
      ? portfolio.presets.prime
      : lookupMode === "thin"
        ? portfolio.presets.thin
        : lookupMode === "flagged"
          ? portfolio.presets.flagged
          : [];

  const decisionTone: "green" | "amber" | "red" =
    customer.pd <= 0.08 ? "green" : customer.pd <= 0.14 ? "amber" : "red";
  const decisionTxt =
    customer.pd <= 0.08
      ? "LOW RISK — STANDARD APPROVE"
      : customer.pd <= 0.14
        ? "BORDERLINE — MANUAL REVIEW"
        : "HIGH RISK — DECLINE RECOMMENDED";

  const shapChartData = [
    { name: customer.reasons[2], val: customer.shaps[2] },
    { name: customer.reasons[1], val: customer.shaps[1] },
    { name: customer.reasons[0], val: customer.shaps[0] },
  ];

  // Cross-sell checks for selected customer
  const cLowPd = customer.pd <= maxXsPd / 100;
  const cNoEws = !customer.ewsAny;
  const cEtb = customer.hasInst || customer.hasCard;
  const cThick = !customer.isThinFile;
  const custOk = cLowPd && cNoEws && (requireEtb ? cEtb : true) && (excludeThin ? cThick : true);

  return (
    <div className="cp-fade-in">
      {/* Selector bar */}
      <Card className="mb-4">
        <div className="grid grid-cols-1 md:grid-cols-[1.2fr_1fr] gap-3 items-end">
          <div>
            <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Choose Customer Group or Test Mode
            </label>
            <select
              value={lookupMode}
              onChange={(e) => handleModeChange(e.target.value as LookupMode)}
              className="w-full rounded-md border px-2.5 py-2 text-[12.5px] font-medium outline-none cursor-pointer"
              style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
            >
              <option value="prime">Prime Safe Customers (Cross-Sell Eligible)</option>
              <option value="thin">New-to-Credit Customers (Thin-File)</option>
              <option value="flagged">High-Risk Flagged Customers</option>
              <option value="search">Search Any Customer ID</option>
              <option value="custom">
                {API_BASE_URL ? "Test Custom Scenario (Live LightGBM + SHAP)" : "Test Custom Scenario (Closest Real Match)"}
              </option>
            </select>
          </div>
          <div>
            {lookupMode === "custom" ? (
              <div className="text-[12px] py-2" style={{ color: "var(--cp-muted)" }}>
                {API_BASE_URL
                  ? liveScoring
                    ? "Calling live LightGBM + SHAP API…"
                    : liveScore
                      ? "Powered by live LightGBM + SHAP backend API."
                      : "Adjust inputs below (live API unavailable — showing closest real holdout match)."
                  : "Adjust inputs below — matches closest real applicant across 46,127 holdout loans."}
              </div>
            ) : lookupMode === "search" ? (
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
                  Enter Holdout Customer ID ({summary.meta.sk_id_min}–{summary.meta.sk_id_max})
                </label>
                <input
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
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
                  Pick Customer ID (Top 100)
                </label>
                <select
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
      </Card>

      {/* Custom Scenario Panel */}
      {lookupMode === "custom" && (
        <Card className="mb-4">
          <CardHeader
            title="Test Custom Applicant Conditions"
            subtitle="Adjust income, loan, credit score, or distress flags to find the closest real holdout match"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-[12px]">
            <div className="space-y-2.5">
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>Loan Type</label>
                <select
                  value={csContract}
                  onChange={(e) => setCsContract(e.target.value as "Cash loans" | "Revolving loans")}
                  className="w-full rounded-md border px-2 py-1.5"
                  style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
                >
                  <option value="Cash loans">Cash loans</option>
                  <option value="Revolving loans">Revolving loans</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>Annual Income</label>
                <input type="number" step={10000} min={20000} max={2000000} value={csIncome} onChange={(e) => setCsIncome(Number(e.target.value) || 20000)} className="w-full rounded-md border px-2 py-1.5 font-mono-num" style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }} />
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>Loan Requested</label>
                <input type="number" step={25000} min={30000} max={3000000} value={csCredit} onChange={(e) => setCsCredit(Number(e.target.value) || 30000)} className="w-full rounded-md border px-2 py-1.5 font-mono-num" style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }} />
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>EMI Amount</label>
                <input type="number" step={1000} min={2000} max={300000} value={csAnnuity} onChange={(e) => setCsAnnuity(Number(e.target.value) || 2000)} className="w-full rounded-md border px-2 py-1.5 font-mono-num" style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }} />
              </div>
            </div>

            <div className="space-y-3">
              <label className="flex items-center gap-2 font-semibold cursor-pointer">
                <input type="checkbox" checked={csHasBureau} onChange={(e) => setCsHasBureau(e.target.checked)} />
                <span>Has Credit Bureau File</span>
              </label>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>Credit Score</span><span className="font-mono-num">{csExt2.toFixed(2)}</span>
                </div>
                <input type="range" min={0.05} max={0.85} step={0.01} value={csExt2} disabled={!csHasBureau} onChange={(e) => setCsExt2(Number(e.target.value))} className="cp-slider" />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>Job Tenure (yrs)</span><span className="font-mono-num">{csEmpYears.toFixed(1)}</span>
                </div>
                <input type="range" min={0} max={35} step={0.5} value={csEmpYears} onChange={(e) => setCsEmpYears(Number(e.target.value))} className="cp-slider" />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>Age (yrs)</span><span className="font-mono-num">{csAge}</span>
                </div>
                <input type="range" min={21} max={69} step={1} value={csAge} onChange={(e) => setCsAge(Number(e.target.value))} className="cp-slider" />
              </div>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>Other Bank Overdue</label>
                <input type="number" step={5000} min={0} max={500000} disabled={!csHasBureau} value={csBurOverdue} onChange={(e) => setCsBurOverdue(Number(e.target.value) || 0)} className="w-full rounded-md border px-2 py-1.5 font-mono-num disabled:opacity-40" style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }} />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>New Loans (6m)</span><span className="font-mono-num">{csBurRecent6m}</span>
                </div>
                <input type="range" min={0} max={8} step={1} value={csBurRecent6m} disabled={!csHasBureau} onChange={(e) => setCsBurRecent6m(Number(e.target.value))} className="cp-slider" />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>Active Debt Ratio</span><span className="font-mono-num">{csBurActiveRatio}%</span>
                </div>
                <input type="range" min={0} max={120} step={5} value={csBurActiveRatio} disabled={!csHasBureau} onChange={(e) => setCsBurActiveRatio(Number(e.target.value))} className="cp-slider" />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>Max EMI Days Late (6m)</span><span className="font-mono-num">{csInstDpd6m}d</span>
                </div>
                <input type="range" min={0} max={120} step={5} value={csInstDpd6m} onChange={(e) => setCsInstDpd6m(Number(e.target.value))} className="cp-slider" />
              </div>
            </div>

            <div className="space-y-3">
              <div className="flex flex-wrap gap-3">
                <label className="flex items-center gap-1.5 font-semibold cursor-pointer">
                  <input type="checkbox" checked={csHasInst} onChange={(e) => setCsHasInst(e.target.checked)} />
                  <span>Past EMI</span>
                </label>
                <label className="flex items-center gap-1.5 font-semibold cursor-pointer">
                  <input type="checkbox" checked={csHasCard} onChange={(e) => setCsHasCard(e.target.checked)} />
                  <span>Credit Card</span>
                </label>
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>Card Usage</span><span className="font-mono-num">{csCcUtil}%</span>
                </div>
                <input type="range" min={0} max={120} step={5} value={csCcUtil} disabled={!csHasCard} onChange={(e) => setCsCcUtil(Number(e.target.value))} className="cp-slider" />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>60-Day Card Jump</span><span className="font-mono-num">{csCcSpike}%</span>
                </div>
                <input type="range" min={-30} max={80} step={5} value={csCcSpike} disabled={!csHasCard} onChange={(e) => setCsCcSpike(Number(e.target.value))} className="cp-slider" />
              </div>
              <div>
                <div className="flex justify-between text-[11px] mb-1.5" style={{ color: "var(--cp-muted)" }}>
                  <span>ATM Cash Withdrawals</span><span className="font-mono-num">{csCcAtm}%</span>
                </div>
                <input type="range" min={0} max={80} step={5} value={csCcAtm} disabled={!csHasCard} onChange={(e) => setCsCcAtm(Number(e.target.value))} className="cp-slider" />
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* Main 2-column Scorecard + Cross-Sell */}
      <div className="grid grid-cols-1 xl:grid-cols-[1.05fr_1fr] gap-4">
        {/* Left: Scorecard */}
        <Card>
          <CardHeader
            title="Customer Risk Scorecard"
            subtitle="Underwriting grade, data coverage, and top 3 risk drivers"
          />

          <DecisionBanner
            tone={decisionTone}
            eyebrow={`UNDERWRITING DECISION · ${lookupMode === "custom" ? "CUSTOM TEST" : `ID ${customer.id}`}`}
            title={decisionTxt}
            right={
              <>
                <Badge tone={gradeTone(customer.riskGrade)}>{customer.riskGrade}</Badge>
                <Badge tone={lookupMode === "custom" ? "neutral" : customer.target === 1 ? "red" : "green"}>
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
              <div className="text-[11px]" style={{ color: "var(--cp-muted)" }}>Default Risk (PD)</div>
              <div className="font-mono-num text-[18px] font-bold">{fmtPct(customer.pd * 100, 2)}</div>
            </div>
            <div>
              <div className="text-[11px]" style={{ color: "var(--cp-muted)" }}>Baseline Score</div>
              <div className="font-mono-num text-[18px] font-bold" style={{ color: "var(--cp-slate)" }}>
                {customer.pdLr !== null ? fmtPct(customer.pdLr * 100, 2) : "N/A"}
              </div>
            </div>
            <div>
              <div className="text-[11px]" style={{ color: "var(--cp-muted)" }}>Loan Requested</div>
              <div className="font-mono-num text-[18px] font-bold">{fmtInt(customer.credit)}</div>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 mb-3">
            <Badge tone="neutral">Bureau: {customer.hasBureau ? "Yes" : "No"}</Badge>
            <Badge tone="neutral">Card: {customer.hasCard ? "Yes" : "No"}</Badge>
            <Badge tone="neutral">EMIs: {customer.hasInst ? "Yes" : "No"}</Badge>
            <Badge tone={customer.isThinFile ? "amber" : "green"}>
              {customer.isThinFile ? "New to Credit" : "Credit File Exists"}
            </Badge>
          </div>

          <div className="overflow-x-auto rounded-lg border mb-4" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <tbody>
                {[
                  ["Loan Type & Job", `${customer.contractType} · ${customer.incomeType}`],
                  ["Income & EMI Load (DTI)", `${fmtInt(customer.income)} · ${customer.dti !== null ? fmtPct(customer.dti * 100, 1) : "N/A"}`],
                  ["Bureau Score & Overdue", `${customer.ext2 !== null ? customer.ext2.toFixed(2) : "Missing"} · Overdue: ${customer.overdue !== null ? fmtInt(customer.overdue) : "No Bureau Record"}`],
                  ["Card Usage & Late EMI (6m)", `${customer.ccUtil !== null ? fmtPct(customer.ccUtil * 100, 0) : "No Card"} · Max Late: ${customer.dpd6m !== null ? `${customer.dpd6m} days` : "No EMI History"}`],
                  ["Warning Alerts", triggerNames(customer)],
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
            title="Top 3 Reasons Behind This Score"
            subtitle="Red bars increase default risk; green bars reduce risk"
          />
          <div className="h-[190px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={shapChartData}
                layout="vertical"
                margin={{ top: 4, right: 20, left: 6, bottom: 4 }}
              >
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
                  width={175}
                  tick={{ fontSize: 10.5, fill: p.text }}
                  axisLine={false}
                  tickLine={false}
                />
                <ReferenceLine x={0} stroke={p.muted} />
                <Tooltip
                  contentStyle={{ background: p.tooltipBg, border: "none", borderRadius: 8, color: p.tooltipText, fontSize: 12 }}
                  itemStyle={{ color: p.tooltipText }}
                  labelStyle={{ fontWeight: 700, color: p.tooltipText }}
                  formatter={(v: number) => [v.toFixed(3), "Risk Impact (log-odds)"]}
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

        {/* Right: Cross-Sell */}
        <Card>
          <CardHeader
            title="Personal Loan Cross-Sell Eligibility"
            subtitle="Filters safe existing customers for an 80/20 test-control campaign"
          />

          <div className="grid grid-cols-2 gap-4 mb-3">
            <div>
              <label className="flex justify-between text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
                <span>Max Risk Allowed (%)</span>
                <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{maxXsPd.toFixed(1)}%</span>
              </label>
              <input type="range" min={2} max={12} step={0.5} value={maxXsPd} onChange={(e) => setMaxXsPd(Number(e.target.value))} className="cp-slider" />
            </div>
            <div>
              <label className="flex justify-between text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
                <span>Loss If Defaulted (%)</span>
                <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{xsLgdPct.toFixed(0)}%</span>
              </label>
              <input type="range" min={40} max={90} step={5} value={xsLgdPct} onChange={(e) => setXsLgdPct(Number(e.target.value))} className="cp-slider" />
            </div>
            <div>
              <label className="flex justify-between text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
                <span>Net Interest Spread (%)</span>
                <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{xsSpreadPct.toFixed(1)}%</span>
              </label>
              <input type="range" min={4} max={16} step={0.5} value={xsSpreadPct} onChange={(e) => setXsSpreadPct(Number(e.target.value))} className="cp-slider" />
            </div>
            <div>
              <label className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
                Campaign + Ops Cost
              </label>
              <input
                type="number"
                min={0}
                max={5000}
                step={250}
                value={xsOpsCost}
                onChange={(e) => setXsOpsCost(Math.max(0, Number(e.target.value) || 0))}
                className="w-full rounded-md border px-2.5 py-1 text-[12px] font-mono-num"
                style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-text)" }}
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-4 text-[12px] mb-3">
            <label className="flex items-center gap-1.5 font-medium cursor-pointer">
              <input type="checkbox" checked={requireEtb} onChange={(e) => setRequireEtb(e.target.checked)} />
              <span>Must Have Past Bank History (Card or EMI)</span>
            </label>
            <label className="flex items-center gap-1.5 font-medium cursor-pointer">
              <input type="checkbox" checked={excludeThin} onChange={(e) => setExcludeThin(e.target.checked)} />
              <span>Exclude New-to-Credit (Thin-File)</span>
            </label>
          </div>

          <DecisionBanner
            tone={custOk ? "green" : "red"}
            eyebrow="CROSS-SELL VERDICT"
            title={custOk ? "QUALIFIED FOR PRE-APPROVED OFFER" : "NOT ELIGIBLE FOR CROSS-SELL"}
          />

          <div className="overflow-x-auto rounded-lg border mb-3" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-1.5">Check</th>
                  <th className="text-right font-semibold px-3 py-1.5">Status</th>
                </tr>
              </thead>
              <tbody>
                {[
                  [`Risk <= ${maxXsPd.toFixed(1)}%`, cLowPd ? "PASS" : `FAIL (${(customer.pd * 100).toFixed(1)}%)`, cLowPd ? "green" : "red"],
                  ["No Warning Alerts", cNoEws ? "PASS" : "FAIL", cNoEws ? "green" : "red"],
                  ["Existing Bank History", cEtb ? "PASS" : requireEtb ? "FAIL" : "SKIPPED", cEtb ? "green" : requireEtb ? "red" : "neutral"],
                  ["Credit Bureau File", cThick ? "PASS" : excludeThin ? "FAIL" : "SKIPPED", cThick ? "green" : excludeThin ? "red" : "neutral"],
                ].map(([label, status, tone]) => (
                  <tr key={label} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-1.5 font-medium">{label}</td>
                    <td className="text-right px-3 py-1.5">
                      <Badge tone={tone as "green" | "red" | "neutral"}>{status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div
            className="rounded-lg border px-3.5 py-2.5 mb-3 text-[12px] tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)" }}
          >
            <div className="text-[11px] font-bold uppercase tracking-wide mb-1" style={{ color: "var(--cp-text)" }}>
              Eligible Pool (80% Offer / 20% Control)
            </div>
            <div style={{ color: "var(--cp-slate)" }}>
              Qualified: <strong>{fmtInt(poolStats.nPool)}</strong> ({fmtPct((100 * poolStats.nPool) / portfolio.n, 1)}) · Offer (80%):{" "}
              <strong>{fmtInt(poolStats.nTreat)}</strong> · Control (20%): <strong>{fmtInt(poolStats.nCtrl)}</strong>
              <br />
              Avg Risk: <strong>{fmtPct(poolStats.meanPdPct, 2)}</strong> · Observed Defaults:{" "}
              <strong>{fmtPct(poolStats.obsBadPct, 2)}</strong>
            </div>
          </div>

          <CardHeader
            title="What-If Conversion Scenarios"
            subtitle="Projected profit if 3%, 5%, or 8% of the 80% offer group accept"
          />
          <div className="overflow-x-auto rounded-lg border mb-3" style={{ borderColor: "var(--cp-border)" }}>
            <table className="w-full text-[12px]">
              <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
                <tr>
                  <th className="text-left font-semibold px-3 py-2">Take-Up</th>
                  <th className="text-right font-semibold px-2.5 py-2">New Loans</th>
                  <th className="text-right font-semibold px-2.5 py-2">Loan Value (M)</th>
                  <th className="text-right font-semibold px-3 py-2">Expected Profit (M)</th>
                </tr>
              </thead>
              <tbody>
                {poolStats.scenarios.map((s) => (
                  <tr key={s.takeUp} className="border-t" style={{ borderColor: "var(--cp-border)" }}>
                    <td className="px-3 py-2 font-semibold">{s.takeUp}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{fmtInt(s.newLoans)}</td>
                    <td className="text-right px-2.5 py-2 font-mono-num">{s.loanValueM.toFixed(1)}</td>
                    <td className="text-right px-3 py-2 font-mono-num font-semibold" style={{ color: s.expectedProfitM >= 0 ? "var(--cp-green)" : "var(--cp-crimson)" }}>
                      {s.expectedProfitM.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {poolStats.nPool > 0 && (
            <button
              type="button"
              onClick={handleDownloadCampaign}
              className="inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-[12px] font-semibold text-white cursor-pointer transition-opacity hover:opacity-90"
              style={{ background: "var(--cp-primary)" }}
            >
              <Download size={14} />
              Download 80/20 Campaign List CSV ({fmtInt(poolStats.nPool)} rows)
            </button>
          )}
        </Card>
      </div>

      <Accordion title="Quick Guide: How Customer Check & 80/20 Test Work">
        <ul className="list-disc pl-5 space-y-1">
          <li>
            <strong>Risk Score &amp; Grade:</strong> Predicted chance of default (<code className="font-mono-num">A</code> = safest under 4%, <code className="font-mono-num">E</code> = riskiest 22%+).
          </li>
          <li>
            <strong>Top 3 Reasons:</strong> Main factors raising or lowering this customer&apos;s risk score.
          </li>
          <li>
            <strong>80/20 Test:</strong> Send offers to 80% of safe customers and hold back 20% as a control group to measure true campaign impact.
          </li>
        </ul>
      </Accordion>
    </div>
  );
}
