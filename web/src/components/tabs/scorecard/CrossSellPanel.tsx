"use client";

import React, { useMemo, useState } from "react";
import { Download } from "lucide-react";
import {
  FLAG_EWS_ANY,
  FLAG_HAS_CARD,
  FLAG_HAS_INST,
  FLAG_IS_THIN,
  FLAG_TARGET,
  isDeterministicTreatment,
} from "@/lib/flags";
import { downloadCsv, fmtInt, fmtPct } from "@/lib/format";
import type { CustomerRecord, PortfolioData } from "@/lib/types";
import { Badge, Card, CardHeader, DecisionBanner } from "../../ui";

const OFFER_INCOME_CAP_MULT = 2.5;

export function CrossSellPanel({
  portfolio,
  customer,
}: {
  portfolio: PortfolioData;
  customer: CustomerRecord;
}) {
  const [maxXsPd, setMaxXsPd] = useState<number>(6.0);
  const [xsSpreadPct, setXsSpreadPct] = useState<number>(10.0);
  const [xsLgdPct, setXsLgdPct] = useState<number>(70.0);
  const [xsOpsCost, setXsOpsCost] = useState<number>(1500);
  const [requireEtb, setRequireEtb] = useState<boolean>(true);
  const [excludeThin, setExcludeThin] = useState<boolean>(true);

  const poolStats = useMemo(() => {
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
      sumBad += (f & FLAG_TARGET) !== 0 ? 1 : 0;

      if (treat) {
        nTreat += 1;
        const ticket = Math.min(c.credit[i], OFFER_INCOME_CAP_MULT * c.income[i]);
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
    if (poolStats.nPool === 0) return;
    const c = portfolio.cols;
    const d = portfolio.dict;
    const headers = [
      "SK_ID_CURR",
      "pd_calibrated",
      "risk_grade",
      "AMT_CREDIT",
      "AMT_INCOME_TOTAL",
      "offer_ticket_cap_2_5x",
      "campaign_arm",
    ];
    const rows = poolStats.poolIndices.map((idx, pos) => [
      c.id[idx],
      c.pd[idx],
      d.riskGrades[c.grade[idx]],
      c.credit[idx],
      c.income[idx],
      Math.min(c.credit[idx], OFFER_INCOME_CAP_MULT * c.income[idx]),
      poolStats.poolArms[pos] ? "Treatment_80pct" : "Control_20pct",
    ]);
    downloadCsv("creditpulse_cross_sell_80_20_cohort.csv", headers, rows);
  };

  const cLowPd = customer.pd <= maxXsPd / 100;
  const cNoEws = !customer.ewsAny;
  const cEtb = customer.hasInst || customer.hasCard;
  const cThick = !customer.isThinFile;
  const custOk = cLowPd && cNoEws && (requireEtb ? cEtb : true) && (excludeThin ? cThick : true);

  return (
    <Card>
      <CardHeader
        title="Cross-Sell Eligibility & 80/20 Split"
        subtitle={`Deterministic SK_ID_CURR hash split; offer ticket capped at min(AMT_CREDIT, ${OFFER_INCOME_CAP_MULT}x income).`}
      />

      <div className="grid grid-cols-2 gap-4 mb-3">
        <div>
          <label htmlFor="xs-pd" className="flex justify-between text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
            <span>Max Risk (%)</span>
            <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{maxXsPd.toFixed(1)}%</span>
          </label>
          <input id="xs-pd" type="range" min={2} max={12} step={0.5} value={maxXsPd} onChange={(e) => setMaxXsPd(Number(e.target.value))} className="cp-slider" />
        </div>
        <div>
          <label htmlFor="xs-lgd" className="flex justify-between text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
            <span>LGD (%)</span>
            <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{xsLgdPct.toFixed(0)}%</span>
          </label>
          <input id="xs-lgd" type="range" min={40} max={90} step={5} value={xsLgdPct} onChange={(e) => setXsLgdPct(Number(e.target.value))} className="cp-slider" />
        </div>
        <div>
          <label htmlFor="xs-spread" className="flex justify-between text-[11px] font-semibold mb-1.5" style={{ color: "var(--cp-muted)" }}>
            <span>Net Spread (%)</span>
            <span className="font-mono-num" style={{ color: "var(--cp-text)" }}>{xsSpreadPct.toFixed(1)}%</span>
          </label>
          <input id="xs-spread" type="range" min={4} max={16} step={0.5} value={xsSpreadPct} onChange={(e) => setXsSpreadPct(Number(e.target.value))} className="cp-slider" />
        </div>
        <div>
          <label htmlFor="xs-ops" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
            Campaign + Ops Cost (units)
          </label>
          <input
            id="xs-ops"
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
          <span>Require bank history (card or EMI)</span>
        </label>
        <label className="flex items-center gap-1.5 font-medium cursor-pointer">
          <input type="checkbox" checked={excludeThin} onChange={(e) => setExcludeThin(e.target.checked)} />
          <span>Exclude thin-file</span>
        </label>
      </div>

      <DecisionBanner
        tone={custOk ? "green" : "red"}
        eyebrow="CROSS-SELL CHECK"
        title={custOk ? "QUALIFIED FOR OFFER" : "NOT ELIGIBLE"}
      />

      <div className="overflow-x-auto rounded-lg border mb-3" style={{ borderColor: "var(--cp-border)" }}>
        <table className="w-full text-[12px]">
          <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
            <tr>
              <th className="text-left font-semibold px-3 py-1.5">Rule</th>
              <th className="text-right font-semibold px-3 py-1.5">Status</th>
            </tr>
          </thead>
          <tbody>
            {[
              [`PD <= ${maxXsPd.toFixed(1)}%`, cLowPd ? "PASS" : `FAIL (${(customer.pd * 100).toFixed(1)}%)`, cLowPd ? "green" : "red"],
              ["No EWS alerts", cNoEws ? "PASS" : "FAIL", cNoEws ? "green" : "red"],
              ["Card or EMI history", cEtb ? "PASS" : requireEtb ? "FAIL" : "SKIPPED", cEtb ? "green" : requireEtb ? "red" : "neutral"],
              ["Thick-file bureau", cThick ? "PASS" : excludeThin ? "FAIL" : "SKIPPED", cThick ? "green" : excludeThin ? "red" : "neutral"],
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
          Holdout Pool (80% Treatment / 20% Control)
        </div>
        <div style={{ color: "var(--cp-slate)" }}>
          Qualified: <strong>{fmtInt(poolStats.nPool)}</strong> ({fmtPct((100 * poolStats.nPool) / portfolio.n, 1)}) | Treatment:{" "}
          <strong>{fmtInt(poolStats.nTreat)}</strong> | Control: <strong>{fmtInt(poolStats.nCtrl)}</strong>
          <br />
          Mean PD: <strong>{fmtPct(poolStats.meanPdPct, 2)}</strong> | Observed Default:{" "}
          <strong>{fmtPct(poolStats.obsBadPct, 2)}</strong>
        </div>
      </div>

      <CardHeader
        title="Conversion Sensitivity (Scenario Proxy)"
        subtitle="Assumed take-up rates on treatment arm (Home Credit has no campaign response labels)"
      />
      <div className="overflow-x-auto rounded-lg border mb-3" style={{ borderColor: "var(--cp-border)" }}>
        <table className="w-full text-[12px]">
          <thead style={{ background: "var(--cp-sub-card)", color: "var(--cp-muted)" }}>
            <tr>
              <th className="text-left font-semibold px-3 py-2">Take-Up</th>
              <th className="text-right font-semibold px-2.5 py-2">New Loans</th>
              <th className="text-right font-semibold px-2.5 py-2">Exposure (M)</th>
              <th className="text-right font-semibold px-3 py-2">1-Period Profit (M)</th>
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
          Export 80/20 Cohort CSV ({fmtInt(poolStats.nPool)} rows)
        </button>
      )}
    </Card>
  );
}
