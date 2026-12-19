"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import type { Tone } from "@/lib/format";

export interface ChartPalette {
  canvas: string;
  card: string;
  subCard: string;
  border: string;
  grid: string;
  text: string;
  slate: string;
  muted: string;
  primary: string;
  secondary: string;
  green: string;
  amber: string;
  crimson: string;
  fillArea: string;
  heatLow: string;
  heatMid: string;
  heatHigh: string;
  tooltipBg: string;
  tooltipText: string;
}

export function getChartPalette(dark: boolean): ChartPalette {
  if (dark) {
    return {
      canvas: "#0B1120",
      card: "#111827",
      subCard: "#182234",
      border: "#263348",
      grid: "#1E293B",
      text: "#F1F5F9",
      slate: "#CBD5E1",
      muted: "#94A3B8",
      primary: "#60A5FA",
      secondary: "#94A3B8",
      green: "#4ADE80",
      amber: "#FBBF24",
      crimson: "#F87171",
      fillArea: "rgba(96, 165, 250, 0.14)",
      heatLow: "#1E293B",
      heatMid: "#475569",
      heatHigh: "#DC2626",
      tooltipBg: "#0F172A",
      tooltipText: "#F8FAFC",
    };
  }
  return {
    canvas: "#F4F6F9",
    card: "#FFFFFF",
    subCard: "#F8FAFC",
    border: "#E2E8F0",
    grid: "#F1F5F9",
    text: "#0F172A",
    slate: "#334155",
    muted: "#64748B",
    primary: "#0B1F3A",
    secondary: "#334155",
    green: "#15803D",
    amber: "#B45309",
    crimson: "#B91C1C",
    fillArea: "rgba(11, 31, 58, 0.08)",
    heatLow: "#F8FAFC",
    heatMid: "#CBD5E1",
    heatHigh: "#B91C1C",
    tooltipBg: "#0B1F3A",
    tooltipText: "#FFFFFF",
  };
}

export interface KpiItem {
  label: string;
  value: string;
  sub: string;
  tag?: string;
  tone?: Tone;
}

const TAG_STYLE: Record<Tone, React.CSSProperties> = {
  neutral: {
    background: "var(--cp-sub-card)",
    color: "var(--cp-slate)",
    border: "1px solid var(--cp-border)",
  },
  green: {
    background: "var(--cp-green-bg)",
    color: "var(--cp-green)",
  },
  amber: {
    background: "var(--cp-amber-bg)",
    color: "var(--cp-amber)",
  },
  red: {
    background: "var(--cp-crimson-bg)",
    color: "var(--cp-crimson)",
  },
};

export function KpiStrip({ items }: { items: KpiItem[] }) {
  return (
    <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-4">
      {items.map((item) => (
        <div
          key={item.label}
          className="rounded-[10px] border px-4 py-3.5 transition-colors"
          style={{
            background: "var(--cp-card)",
            borderColor: "var(--cp-border)",
            boxShadow: "var(--cp-shadow)",
          }}
        >
          <div className="flex items-center justify-between gap-2 mb-1.5">
            <span
              className="text-[11.5px] font-semibold leading-tight"
              style={{ color: "var(--cp-muted)" }}
            >
              {item.label}
            </span>
            {item.tag && (
              <span
                className="text-[10.5px] font-semibold px-1.5 py-0.5 rounded whitespace-nowrap tabular-nums"
                style={TAG_STYLE[item.tone ?? "neutral"]}
              >
                {item.tag}
              </span>
            )}
          </div>
          <div
            className="font-mono-num text-[22px] font-bold leading-tight tracking-tight"
            style={{ color: "var(--cp-text)" }}
          >
            {item.value}
          </div>
          <div
            className="text-[11.5px] mt-1 tabular-nums truncate"
            style={{ color: "var(--cp-muted)" }}
            title={item.sub}
          >
            {item.sub}
          </div>
        </div>
      ))}
    </div>
  );
}

export function Card({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`rounded-[10px] border p-4 ${className}`}
      style={{
        background: "var(--cp-card)",
        borderColor: "var(--cp-border)",
        boxShadow: "var(--cp-shadow)",
      }}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: string;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
      <div>
        <h3
          className="text-[14.5px] font-bold leading-snug tracking-tight"
          style={{ color: "var(--cp-text)" }}
        >
          {title}
        </h3>
        {subtitle && (
          <p className="text-[12px] mt-0.5" style={{ color: "var(--cp-muted)" }}>
            {subtitle}
          </p>
        )}
      </div>
      {right}
    </div>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: Tone;
}) {
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 rounded-[5px] text-[11px] font-semibold tabular-nums whitespace-nowrap"
      style={TAG_STYLE[tone]}
    >
      {children}
    </span>
  );
}

export function DecisionBanner({
  tone,
  eyebrow,
  title,
  right,
}: {
  tone: "green" | "amber" | "red";
  eyebrow: string;
  title: string;
  right?: React.ReactNode;
}) {
  const styles: Record<"green" | "amber" | "red", React.CSSProperties> = {
    green: {
      background: "var(--cp-green-bg)",
      borderColor: "var(--cp-green-border)",
      color: "var(--cp-green)",
    },
    amber: {
      background: "var(--cp-amber-bg)",
      borderColor: "var(--cp-amber-border)",
      color: "var(--cp-amber)",
    },
    red: {
      background: "var(--cp-crimson-bg)",
      borderColor: "var(--cp-crimson-border)",
      color: "var(--cp-crimson)",
    },
  };
  return (
    <div
      className="rounded-lg border px-3.5 py-2.5 mb-3 flex flex-wrap items-center justify-between gap-2"
      style={styles[tone]}
    >
      <div>
        <div className="text-[10.5px] font-bold uppercase tracking-wider opacity-85">
          {eyebrow}
        </div>
        <div className="text-[14.5px] font-bold leading-snug">{title}</div>
      </div>
      {right && <div className="flex flex-wrap items-center gap-1.5">{right}</div>}
    </div>
  );
}

export function ProgressCell({
  value,
  max,
  label,
  tone = "primary",
}: {
  value: number;
  max: number;
  label: string;
  tone?: "primary" | "red" | "amber" | "green";
}) {
  const pct = Math.max(0, Math.min(100, (value / Math.max(max, 1e-9)) * 100));
  const colorMap = {
    primary: "var(--cp-primary)",
    red: "var(--cp-crimson)",
    amber: "var(--cp-amber)",
    green: "var(--cp-green)",
  };
  return (
    <div className="flex items-center gap-2 min-w-[96px]">
      <div
        className="h-1.5 flex-1 rounded-full overflow-hidden"
        style={{ background: "var(--cp-border)" }}
      >
        <div
          className="h-full rounded-full transition-all"
          style={{ width: `${pct}%`, background: colorMap[tone] }}
        />
      </div>
      <span className="font-mono-num text-[11.5px] w-12 text-right">{label}</span>
    </div>
  );
}

export function Accordion({
  title,
  defaultOpen = false,
  children,
}: {
  title: string;
  defaultOpen?: boolean;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div
      className="rounded-[10px] border overflow-hidden mt-3"
      style={{
        background: "var(--cp-card)",
        borderColor: "var(--cp-border)",
      }}
    >
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full px-4 py-2.5 flex items-center gap-2 text-left text-[12.5px] font-semibold cursor-pointer hover:opacity-85 transition-opacity"
        style={{ color: "var(--cp-text)" }}
      >
        {open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
        <span>{title}</span>
      </button>
      {open && (
        <div
          className="px-4 pb-3.5 pt-2 border-t text-[12.5px] leading-relaxed"
          style={{ borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
        >
          {children}
        </div>
      )}
    </div>
  );
}

export function LoadingPortfolioBanner({ label }: { label: string }) {
  return (
    <div
      className="rounded-[10px] border px-4 py-6 flex items-center justify-center gap-3 text-[13px] font-medium"
      style={{
        background: "var(--cp-card)",
        borderColor: "var(--cp-border)",
        color: "var(--cp-muted)",
      }}
    >
      <span
        className="inline-block w-4 h-4 rounded-full border-2 border-t-transparent animate-spin"
        style={{ borderColor: "var(--cp-primary)", borderTopColor: "transparent" }}
      />
      <span>{label}</span>
    </div>
  );
}

export function PortfolioErrorCard({ error }: { error: string }) {
  return (
    <div
      className="rounded-[10px] border px-4 py-6 text-center text-[13px]"
      style={{
        background: "var(--cp-crimson-bg)",
        borderColor: "var(--cp-crimson-border)",
        color: "var(--cp-crimson)",
      }}
    >
      <div className="font-bold mb-1">Holdout portfolio failed to load</div>
      <div className="opacity-90">{error}. Refresh the page or check network connectivity.</div>
    </div>
  );
}
