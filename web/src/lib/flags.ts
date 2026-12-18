import type { CustomerRecord, PortfolioData } from "./types";

export const FLAG_HAS_BUREAU = 1 << 0;
export const FLAG_HAS_CARD = 1 << 1;
export const FLAG_HAS_INST = 1 << 2;
export const FLAG_IS_THIN = 1 << 3;
export const FLAG_R1 = 1 << 4;
export const FLAG_R2 = 1 << 5;
export const FLAG_R3 = 1 << 6;
export const FLAG_R4 = 1 << 7;
export const FLAG_EWS_ANY = 1 << 8;
export const FLAG_TARGET = 1 << 9;
export const FLAG_IS_REVOLVING = 1 << 10;

export function buildIdIndexMap(portfolio: PortfolioData): Map<number, number> {
  const map = new Map<number, number>();
  const ids = portfolio.cols.id;
  for (let i = 0; i < ids.length; i++) {
    map.set(ids[i], i);
  }
  return map;
}

export function getCustomerAt(portfolio: PortfolioData, idx: number): CustomerRecord {
  const c = portfolio.cols;
  const f = c.flags[idx];
  return {
    index: idx,
    id: c.id[idx],
    target: (f & FLAG_TARGET) !== 0 ? 1 : 0,
    contractType: portfolio.dict.contractTypes[c.contract[idx]] ?? "Cash loans",
    incomeType: portfolio.dict.incomeTypes[c.incomeType[idx]] ?? "Unknown",
    riskGrade: portfolio.dict.riskGrades[c.grade[idx]] ?? "C (Standard 8-14%)",
    income: c.income[idx],
    credit: c.credit[idx],
    dti: c.dti[idx],
    ext2: c.ext2[idx],
    overdue: c.overdue[idx],
    ccUtil: c.ccUtil[idx],
    dpd6m: c.dpd6m[idx],
    pd: c.pd[idx],
    pdLr: c.pdLr[idx],
    hasBureau: (f & FLAG_HAS_BUREAU) !== 0,
    hasCard: (f & FLAG_HAS_CARD) !== 0,
    hasInst: (f & FLAG_HAS_INST) !== 0,
    isThinFile: (f & FLAG_IS_THIN) !== 0,
    r1: (f & FLAG_R1) !== 0,
    r2: (f & FLAG_R2) !== 0,
    r3: (f & FLAG_R3) !== 0,
    r4: (f & FLAG_R4) !== 0,
    ewsAny: (f & FLAG_EWS_ANY) !== 0,
    ewsCount: c.ewsCount[idx],
    reasons: [
      portfolio.dict.reasons[c.r1[idx]] ?? "",
      portfolio.dict.reasons[c.r2[idx]] ?? "",
      portfolio.dict.reasons[c.r3[idx]] ?? "",
    ],
    shaps: [c.s1[idx], c.s2[idx], c.s3[idx]],
  };
}

export function triggerCodes(flags: number): string {
  const parts: string[] = [];
  if ((flags & FLAG_R1) !== 0) parts.push("R1");
  if ((flags & FLAG_R2) !== 0) parts.push("R2");
  if ((flags & FLAG_R3) !== 0) parts.push("R3");
  if ((flags & FLAG_R4) !== 0) parts.push("R4");
  return parts.length > 0 ? parts.join(", ") : "None";
}

export function triggerNames(rec: CustomerRecord): string {
  const hits: string[] = [];
  if (rec.r1) hits.push("External Overdue/Stacking");
  if (rec.r2) hits.push("Late/Short EMIs");
  if (rec.r3) hits.push("Card Usage Spike");
  if (rec.r4) hits.push("ATM Cash Drawdown");
  return hits.length > 0 ? hits.join(", ") : "None";
}

/** Deterministic 80/20 Treatment/Control hash matching tab_scorecard.py exactly. */
export function isDeterministicTreatment(skIdCurr: number, treatmentPct = 80): boolean {
  const hashed = Number((BigInt(skIdCurr) * BigInt(2654435761)) % BigInt(100));
  return hashed < treatmentPct;
}
