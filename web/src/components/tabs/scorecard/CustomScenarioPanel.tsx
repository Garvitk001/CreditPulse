"use client";

import React from "react";
import { Card, CardHeader } from "../../ui";

export const OCCUPATION_OPTIONS = [
  "Accountants",
  "Cleaning staff",
  "Cooking staff",
  "Core staff",
  "Drivers",
  "HR staff",
  "High skill tech staff",
  "IT staff",
  "Laborers",
  "Low-skill Laborers",
  "Managers",
  "Medicine staff",
  "Private service staff",
  "Realty agents",
  "Sales staff",
  "Secretaries",
  "Security staff",
  "Waiters/barmen staff",
] as const;

export const INCOME_TYPE_OPTIONS = [
  "Working",
  "Commercial associate",
  "State servant",
  "Pensioner",
  "Unemployed",
  "Student",
  "Businessman",
  "Maternity leave",
] as const;

export interface CustomScenarioState {
  contractType: "Cash loans" | "Revolving loans";
  incomeType: (typeof INCOME_TYPE_OPTIONS)[number];
  occupation: string;
  income: number;
  credit: number;
  annuity: number;
  goodsPrice: number;
  age: number;
  empYears: number;
  isEmployedSentinel: boolean;
  hasBureau: boolean;
  ext1: number | null;
  ext2: number | null;
  ext3: number | null;
  burOverdue: number;
  burRecent6m: number;
  burActiveRatio: number;
  hasInst: boolean;
  instDpd6m: number;
  instLate6m: number;
  instUnderpaid12m: number;
  hasCard: boolean;
  ccUtil: number;
  ccSpike: number;
  ccAtm: number;
}

export function CustomScenarioPanel({
  state,
  onChange,
  hasLiveApi,
}: {
  state: CustomScenarioState;
  onChange: (patch: Partial<CustomScenarioState>) => void;
  hasLiveApi: boolean;
}) {
  const inputStyle: React.CSSProperties = {
    background: "var(--cp-sub-card)",
    borderColor: "var(--cp-border)",
    color: "var(--cp-text)",
  };

  const optScore = (
    id: string,
    label: string,
    val: number | null,
    key: "ext1" | "ext2" | "ext3"
  ) => (
    <div>
      <div className="flex items-center justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
        <label htmlFor={id}>{label}</label>
        <label className="inline-flex items-center gap-1 cursor-pointer">
          <input
            type="checkbox"
            checked={val === null}
            onChange={(e) => onChange({ [key]: e.target.checked ? null : 0.5 })}
          />
          <span>Missing</span>
        </label>
      </div>
      <div className="flex items-center gap-2">
        <input
          id={id}
          type="range"
          min={0.05}
          max={0.85}
          step={0.01}
          disabled={val === null}
          value={val ?? 0.5}
          onChange={(e) => onChange({ [key]: Number(e.target.value) })}
          aria-label={label}
          className="cp-slider"
        />
        <span className="font-mono-num text-[11px] w-9 text-right">
          {val === null ? "N/A" : val.toFixed(2)}
        </span>
      </div>
    </div>
  );

  return (
    <Card className="mb-4">
      <CardHeader
        title="Custom Applicant Inputs"
        subtitle={
          hasLiveApi
            ? "Sent directly to the LightGBM + SHAP API. Missing values stay null instead of being copied or defaulted."
            : "Evaluated locally via closest real holdout match (configure NEXT_PUBLIC_API_URL for live LightGBM scoring)."
        }
      />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-[12px]">
        {/* Column 1: Loan terms */}
        <div className="space-y-2.5">
          <div>
            <label htmlFor="cs-contract" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Loan Type
            </label>
            <select
              id="cs-contract"
              value={state.contractType}
              onChange={(e) => onChange({ contractType: e.target.value as "Cash loans" | "Revolving loans" })}
              className="w-full rounded-md border px-2 py-1.5"
              style={inputStyle}
            >
              <option value="Cash loans">Cash loans</option>
              <option value="Revolving loans">Revolving loans</option>
            </select>
          </div>
          <div>
            <label htmlFor="cs-income" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Annual Income (units)
            </label>
            <input
              id="cs-income"
              type="number"
              step={10000}
              min={20000}
              max={50000000}
              value={state.income}
              onChange={(e) => onChange({ income: Math.max(20000, Number(e.target.value) || 20000) })}
              className="w-full rounded-md border px-2 py-1.5 font-mono-num"
              style={inputStyle}
            />
          </div>
          <div>
            <label htmlFor="cs-credit" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Loan Amount (units)
            </label>
            <input
              id="cs-credit"
              type="number"
              step={25000}
              min={30000}
              max={20000000}
              value={state.credit}
              onChange={(e) => onChange({ credit: Math.max(30000, Number(e.target.value) || 30000) })}
              className="w-full rounded-md border px-2 py-1.5 font-mono-num"
              style={inputStyle}
            />
          </div>
          <div>
            <label htmlFor="cs-goods" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Goods Price (units)
            </label>
            <input
              id="cs-goods"
              type="number"
              step={25000}
              min={30000}
              max={20000000}
              value={state.goodsPrice}
              onChange={(e) => onChange({ goodsPrice: Math.max(30000, Number(e.target.value) || 30000) })}
              className="w-full rounded-md border px-2 py-1.5 font-mono-num"
              style={inputStyle}
            />
          </div>
          <div>
            <label htmlFor="cs-annuity" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              EMI Amount (units)
            </label>
            <input
              id="cs-annuity"
              type="number"
              step={1000}
              min={2000}
              max={2000000}
              value={state.annuity}
              onChange={(e) => onChange({ annuity: Math.max(2000, Number(e.target.value) || 2000) })}
              className="w-full rounded-md border px-2 py-1.5 font-mono-num"
              style={inputStyle}
            />
          </div>
        </div>

        {/* Column 2: Profile & bureau scores */}
        <div className="space-y-2.5">
          <div>
            <label htmlFor="cs-inc-type" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Income Source
            </label>
            <select
              id="cs-inc-type"
              value={state.incomeType}
              onChange={(e) => onChange({ incomeType: e.target.value as (typeof INCOME_TYPE_OPTIONS)[number] })}
              className="w-full rounded-md border px-2 py-1.5"
              style={inputStyle}
            >
              {INCOME_TYPE_OPTIONS.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="cs-occ" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              Occupation (optional)
            </label>
            <select
              id="cs-occ"
              value={state.occupation}
              onChange={(e) => onChange({ occupation: e.target.value })}
              className="w-full rounded-md border px-2 py-1.5"
              style={inputStyle}
            >
              <option value="">Unspecified (null)</option>
              {OCCUPATION_OPTIONS.map((o) => (
                <option key={o} value={o}>{o}</option>
              ))}
            </select>
          </div>
          {optScore("cs-ext1", "External Score 1", state.ext1, "ext1")}
          {optScore("cs-ext2", "External Score 2", state.ext2, "ext2")}
          {optScore("cs-ext3", "External Score 3", state.ext3, "ext3")}
        </div>

        {/* Column 3: Employment & bureau obligations */}
        <div className="space-y-2.5">
          <div>
            <div className="flex justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
              <label htmlFor="cs-age">Age (years)</label>
              <span className="font-mono-num">{state.age}</span>
            </div>
            <input
              id="cs-age"
              type="range"
              min={21}
              max={69}
              step={1}
              value={state.age}
              onChange={(e) => onChange({ age: Number(e.target.value) })}
              className="cp-slider"
            />
          </div>
          <label className="flex items-center gap-2 font-medium cursor-pointer text-[11.5px]">
            <input
              type="checkbox"
              checked={state.isEmployedSentinel}
              onChange={(e) => onChange({ isEmployedSentinel: e.target.checked })}
            />
            <span>Unemployed / Pensioner sentinel</span>
          </label>
          <div>
            <div className="flex justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
              <label htmlFor="cs-emp">Job Tenure (years)</label>
              <span className="font-mono-num">{state.isEmployedSentinel ? "N/A" : state.empYears.toFixed(1)}</span>
            </div>
            <input
              id="cs-emp"
              type="range"
              min={0}
              max={35}
              step={0.5}
              disabled={state.isEmployedSentinel}
              value={state.empYears}
              onChange={(e) => onChange({ empYears: Number(e.target.value) })}
              className="cp-slider"
            />
          </div>
          <label className="flex items-center gap-2 font-medium cursor-pointer text-[11.5px]">
            <input
              type="checkbox"
              checked={state.hasBureau}
              onChange={(e) => onChange({ hasBureau: e.target.checked })}
            />
            <span>Has Bureau File</span>
          </label>
          <div>
            <label htmlFor="cs-ovd" className="block text-[11px] font-semibold mb-1" style={{ color: "var(--cp-muted)" }}>
              External Overdue (units)
            </label>
            <input
              id="cs-ovd"
              type="number"
              step={5000}
              min={0}
              max={50000000}
              disabled={!state.hasBureau}
              value={state.burOverdue}
              onChange={(e) => onChange({ burOverdue: Math.max(0, Number(e.target.value) || 0) })}
              className="w-full rounded-md border px-2 py-1.5 font-mono-num disabled:opacity-40"
              style={inputStyle}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="cs-r6m" className="block text-[10.5px] mb-1" style={{ color: "var(--cp-muted)" }}>
                New Loans (6m)
              </label>
              <input
                id="cs-r6m"
                type="number"
                min={0}
                max={20}
                disabled={!state.hasBureau}
                value={state.burRecent6m}
                onChange={(e) => onChange({ burRecent6m: Math.max(0, Number(e.target.value) || 0) })}
                className="w-full rounded-md border px-2 py-1 font-mono-num disabled:opacity-40"
                style={inputStyle}
              />
            </div>
            <div>
              <label htmlFor="cs-ar" className="block text-[10.5px] mb-1" style={{ color: "var(--cp-muted)" }}>
                Active Debt %
              </label>
              <input
                id="cs-ar"
                type="number"
                min={0}
                max={200}
                step={5}
                disabled={!state.hasBureau}
                value={state.burActiveRatio}
                onChange={(e) => onChange({ burActiveRatio: Math.max(0, Number(e.target.value) || 0) })}
                className="w-full rounded-md border px-2 py-1 font-mono-num disabled:opacity-40"
                style={inputStyle}
              />
            </div>
          </div>
        </div>

        {/* Column 4: EMI & Card behavior */}
        <div className="space-y-2.5">
          <div className="flex flex-wrap gap-3">
            <label className="flex items-center gap-1.5 font-medium cursor-pointer text-[11.5px]">
              <input type="checkbox" checked={state.hasInst} onChange={(e) => onChange({ hasInst: e.target.checked })} />
              <span>EMI History</span>
            </label>
            <label className="flex items-center gap-1.5 font-medium cursor-pointer text-[11.5px]">
              <input type="checkbox" checked={state.hasCard} onChange={(e) => onChange({ hasCard: e.target.checked })} />
              <span>Credit Card</span>
            </label>
          </div>
          <div>
            <div className="flex justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
              <label htmlFor="cs-dpd">Max EMI Late (6m days)</label>
              <span className="font-mono-num">{state.instDpd6m}d</span>
            </div>
            <input
              id="cs-dpd"
              type="range"
              min={0}
              max={120}
              step={5}
              disabled={!state.hasInst}
              value={state.instDpd6m}
              onChange={(e) => onChange({ instDpd6m: Number(e.target.value) })}
              className="cp-slider"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="cs-late6" className="block text-[10.5px] mb-1" style={{ color: "var(--cp-muted)" }}>
                Late EMIs (6m)
              </label>
              <input
                id="cs-late6"
                type="number"
                min={0}
                max={30}
                disabled={!state.hasInst}
                value={state.instLate6m}
                onChange={(e) => onChange({ instLate6m: Math.max(0, Number(e.target.value) || 0) })}
                className="w-full rounded-md border px-2 py-1 font-mono-num disabled:opacity-40"
                style={inputStyle}
              />
            </div>
            <div>
              <label htmlFor="cs-short12" className="block text-[10.5px] mb-1" style={{ color: "var(--cp-muted)" }}>
                Short EMIs (12m)
              </label>
              <input
                id="cs-short12"
                type="number"
                min={0}
                max={30}
                disabled={!state.hasInst}
                value={state.instUnderpaid12m}
                onChange={(e) => onChange({ instUnderpaid12m: Math.max(0, Number(e.target.value) || 0) })}
                className="w-full rounded-md border px-2 py-1 font-mono-num disabled:opacity-40"
                style={inputStyle}
              />
            </div>
          </div>
          <div>
            <div className="flex justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
              <label htmlFor="cs-ccu">Card Util %</label>
              <span className="font-mono-num">{state.ccUtil}%</span>
            </div>
            <input id="cs-ccu" type="range" min={0} max={120} step={5} disabled={!state.hasCard} value={state.ccUtil} onChange={(e) => onChange({ ccUtil: Number(e.target.value) })} className="cp-slider" />
          </div>
          <div>
            <div className="flex justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
              <label htmlFor="cs-ccs">60d Util Jump %</label>
              <span className="font-mono-num">{state.ccSpike}%</span>
            </div>
            <input id="cs-ccs" type="range" min={-30} max={80} step={5} disabled={!state.hasCard} value={state.ccSpike} onChange={(e) => onChange({ ccSpike: Number(e.target.value) })} className="cp-slider" />
          </div>
          <div>
            <div className="flex justify-between text-[11px] mb-1" style={{ color: "var(--cp-muted)" }}>
              <label htmlFor="cs-atm">ATM Cash %</label>
              <span className="font-mono-num">{state.ccAtm}%</span>
            </div>
            <input id="cs-atm" type="range" min={0} max={80} step={5} disabled={!state.hasCard} value={state.ccAtm} onChange={(e) => onChange({ ccAtm: Number(e.target.value) })} className="cp-slider" />
          </div>
        </div>
      </div>
    </Card>
  );
}
