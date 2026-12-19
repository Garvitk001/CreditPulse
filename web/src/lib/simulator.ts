import { FLAG_IS_REVOLVING, FLAG_TARGET } from "./flags";
import type { PortfolioData } from "./types";

export type EadMode = "contract_aware" | "flat_principal";

export interface CutoffMetrics {
  cutoff: number;
  cutoffPct: number;
  approvedCount: number;
  approvalRatePct: number;
  approvedBadRatePct: number;
  totalEad: number;
  expectedLoss: number;
  realizedLossProxy: number;
  netExpectedProfit: number;
  realizedNetProfit: number;
}

export interface GradeDecisionRow {
  riskGrade: string;
  decision: "APPROVE" | "DECLINE";
  loans: number;
  meanPdPct: number;
  actualBadPct: number;
  loanValueM: number;
  expectedLossM: number;
}

export interface CutoffSimulationResult {
  curve: CutoffMetrics[];
  optimal: CutoffMetrics & { breakevenPd: number };
  current: CutoffMetrics;
  gradeSummary: GradeDecisionRow[];
  meanEad: number;
}

/** Analytical 1-period break-even PD where marginal expected profit equals zero. */
export function computeBreakevenPd(
  yieldPct: number,
  cofPct: number,
  lgdPct: number,
  opsCost: number,
  meanEad: number
): number {
  const spread = (yieldPct - cofPct) / 100.0;
  const lgd = lgdPct / 100.0;
  const opsRatio = opsCost / Math.max(meanEad, 1.0);
  const denom = spread + lgd;
  if (denom <= 0) return 0.0;
  return Math.max(0.0, Math.min(1.0, (spread - opsRatio) / denom));
}

export const DEFAULT_CUTOFFS: number[] = (() => {
  const arr: number[] = [0.0];
  for (let i = 0; i <= 66; i++) {
    const val = 0.02 + (i * (0.35 - 0.02)) / 66;
    arr.push(Math.round(val * 10000) / 10000);
  }
  return arr;
})();

// Cache sorted PD index order per portfolio reference so slider drags stay O(N).
const SORTED_ORDER_CACHE = new WeakMap<PortfolioData, Int32Array>();

function getSortedOrder(portfolio: PortfolioData): Int32Array {
  const cached = SORTED_ORDER_CACHE.get(portfolio);
  if (cached) return cached;
  const n = portfolio.n;
  const pdArr = portfolio.cols.pd;
  const order = new Int32Array(n);
  for (let i = 0; i < n; i++) order[i] = i;
  order.sort((a, b) => pdArr[a] - pdArr[b]);
  SORTED_ORDER_CACHE.set(portfolio, order);
  return order;
}

/**
 * 1-period unit-economics cutoff simulation over all holdout rows.
 * Note: single-period proxy (currency-agnostic units; omits loan tenor/NPV/capital charge).
 */
export function simulatePortfolioCutoffs(
  portfolio: PortfolioData,
  params: {
    selectedCutoffPct: number;
    yieldPct: number;
    cofPct: number;
    lgdPct: number;
    opsCost: number;
    ccfPct: number;
    eadMode: EadMode;
  }
): CutoffSimulationResult {
  const n = portfolio.n;
  const pdArr = portfolio.cols.pd;
  const flagsArr = portfolio.cols.flags;
  const creditArr = portfolio.cols.credit;
  const gradeArr = portfolio.cols.grade;
  const gradesDict = portfolio.dict.riskGrades;

  const spread = (params.yieldPct - params.cofPct) / 100.0;
  const lgd = params.lgdPct / 100.0;
  const ccf = params.ccfPct / 100.0;
  const opsCost = params.opsCost;
  const flatPrincipal = params.eadMode === "flat_principal";

  const order = getSortedOrder(portfolio);
  const eadArr = new Float64Array(n);
  let sumEad = 0;
  for (let i = 0; i < n; i++) {
    const isRev = (flagsArr[i] & FLAG_IS_REVOLVING) !== 0;
    const e = flatPrincipal || !isRev ? creditArr[i] : ccf * creditArr[i];
    eadArr[i] = e;
    sumEad += e;
  }

  const sortedPd = new Float64Array(n);
  const prefEad = new Float64Array(n + 1);
  const prefBad = new Float64Array(n + 1);
  const prefExpLoss = new Float64Array(n + 1);
  const prefExpRev = new Float64Array(n + 1);
  const prefRealLoss = new Float64Array(n + 1);
  const prefRealRev = new Float64Array(n + 1);

  for (let k = 0; k < n; k++) {
    const idx = order[k];
    const p = pdArr[idx];
    const e = eadArr[idx];
    const y = (flagsArr[idx] & FLAG_TARGET) !== 0 ? 1.0 : 0.0;

    sortedPd[k] = p;
    prefEad[k + 1] = prefEad[k] + e;
    prefBad[k + 1] = prefBad[k] + y;
    prefExpLoss[k + 1] = prefExpLoss[k] + p * lgd * e;
    prefExpRev[k + 1] = prefExpRev[k] + (1.0 - p) * spread * e;
    prefRealLoss[k + 1] = prefRealLoss[k] + y * lgd * e;
    prefRealRev[k + 1] = prefRealRev[k] + (1.0 - y) * spread * e;
  }

  function evalCutoff(cutoff: number): CutoffMetrics {
    // Strict reject-all guard when cutoff <= 0 (even if a calibrated PD were exactly 0.0).
    if (cutoff <= 0) {
      return {
        cutoff: 0,
        cutoffPct: 0,
        approvedCount: 0,
        approvalRatePct: 0,
        approvedBadRatePct: 0,
        totalEad: 0,
        expectedLoss: 0,
        realizedLossProxy: 0,
        netExpectedProfit: 0,
        realizedNetProfit: 0,
      };
    }

    let lo = 0;
    let hi = n;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (sortedPd[mid] <= cutoff) lo = mid + 1;
      else hi = mid;
    }
    const nApp = lo;
    if (nApp === 0) {
      return {
        cutoff: Math.round(cutoff * 10000) / 10000,
        cutoffPct: Math.round(cutoff * 10000) / 100,
        approvedCount: 0,
        approvalRatePct: 0,
        approvedBadRatePct: 0,
        totalEad: 0,
        expectedLoss: 0,
        realizedLossProxy: 0,
        netExpectedProfit: 0,
        realizedNetProfit: 0,
      };
    }

    const totalOps = nApp * opsCost;
    const el = prefExpLoss[nApp];
    const er = prefExpRev[nApp];
    const rl = prefRealLoss[nApp];
    const rr = prefRealRev[nApp];

    return {
      cutoff: Math.round(cutoff * 10000) / 10000,
      cutoffPct: Math.round(cutoff * 10000) / 100,
      approvedCount: nApp,
      approvalRatePct: Math.round((10000.0 * nApp) / n) / 100,
      approvedBadRatePct: Math.round((10000.0 * prefBad[nApp]) / nApp) / 100,
      totalEad: prefEad[nApp],
      expectedLoss: el,
      realizedLossProxy: rl,
      netExpectedProfit: er - el - totalOps,
      realizedNetProfit: rr - rl - totalOps,
    };
  }

  const curve = DEFAULT_CUTOFFS.map((c) => evalCutoff(c));
  let best = curve[0];
  for (let i = 1; i < curve.length; i++) {
    if (curve[i].netExpectedProfit > best.netExpectedProfit) {
      best = curve[i];
    }
  }

  const meanEad = n > 0 ? sumEad / n : 0;
  const breakevenPd = computeBreakevenPd(
    params.yieldPct,
    params.cofPct,
    params.lgdPct,
    opsCost,
    meanEad
  );

  const selectedCutoff = params.selectedCutoffPct / 100.0;
  const current = evalCutoff(selectedCutoff);

  const buckets = new Map<
    string,
    {
      gradeIdx: number;
      riskGrade: string;
      decision: "APPROVE" | "DECLINE";
      loans: number;
      sumPd: number;
      sumBad: number;
      sumEad: number;
      sumEl: number;
    }
  >();

  for (let i = 0; i < n; i++) {
    const gIdx = gradeArr[i];
    const riskGrade = gradesDict[gIdx] ?? "Unknown";
    const p = pdArr[i];
    const decision: "APPROVE" | "DECLINE" =
      selectedCutoff > 0 && p <= selectedCutoff ? "APPROVE" : "DECLINE";
    const key = `${gIdx}|${decision}`;
    let b = buckets.get(key);
    if (!b) {
      b = {
        gradeIdx: gIdx,
        riskGrade,
        decision,
        loans: 0,
        sumPd: 0,
        sumBad: 0,
        sumEad: 0,
        sumEl: 0,
      };
      buckets.set(key, b);
    }
    const e = eadArr[i];
    b.loans += 1;
    b.sumPd += p;
    b.sumBad += (flagsArr[i] & FLAG_TARGET) !== 0 ? 1 : 0;
    b.sumEad += e;
    b.sumEl += p * lgd * e;
  }

  const gradeSummary: GradeDecisionRow[] = Array.from(buckets.values())
    .sort((a, b) => a.gradeIdx - b.gradeIdx || (a.decision === "APPROVE" ? -1 : 1))
    .map((b) => ({
      riskGrade: b.riskGrade,
      decision: b.decision,
      loans: b.loans,
      meanPdPct: Math.round((10000.0 * b.sumPd) / b.loans) / 100,
      actualBadPct: Math.round((10000.0 * b.sumBad) / b.loans) / 100,
      loanValueM: Math.round(b.sumEad / 1e5) / 10,
      expectedLossM: Math.round(b.sumEl / 1e5) / 10,
    }));

  return {
    curve,
    optimal: { ...best, breakevenPd },
    current,
    gradeSummary,
    meanEad,
  };
}
