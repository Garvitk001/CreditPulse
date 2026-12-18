"use client";

import React, { useEffect, useState } from "react";
import { Activity, AlertTriangle, BarChart3, Moon, ShieldCheck, Sliders, Sun, UserCheck } from "lucide-react";
import type { PortfolioData, SummaryData } from "@/lib/types";
import { TabAudit } from "./tabs/TabAudit";
import { TabCutoff } from "./tabs/TabCutoff";
import { TabEws } from "./tabs/TabEws";
import { TabMis } from "./tabs/TabMis";
import { TabScorecard } from "./tabs/TabScorecard";

type TabKey = "mis" | "ews" | "cutoff" | "scorecard" | "audit";

const TABS: Array<{ key: TabKey; label: string; icon: React.ComponentType<{ size?: number }> }> = [
  { key: "mis", label: "Portfolio Overview", icon: BarChart3 },
  { key: "ews", label: "Early Warnings", icon: AlertTriangle },
  { key: "cutoff", label: "Profit & Cutoff", icon: Sliders },
  { key: "scorecard", label: "Customer Check", icon: UserCheck },
  { key: "audit", label: "How It Works & Audit", icon: ShieldCheck },
];

export function CreditPulseApp({ summary }: { summary: SummaryData }) {
  const [activeTab, setActiveTab] = useState<TabKey>("mis");
  const [dark, setDark] = useState<boolean>(false);
  const [portfolio, setPortfolio] = useState<PortfolioData | null>(null);
  const [portfolioLoading, setPortfolioLoading] = useState<boolean>(false);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);

  // Sync dark mode class on <html>
  useEffect(() => {
    const root = document.documentElement;
    if (dark) root.classList.add("dark");
    else root.classList.remove("dark");
  }, [dark]);

  // Lazy-load 46,127 holdout cohort once (in background right after mount so Tabs 2/3/4 are instant!)
  useEffect(() => {
    let cancelled = false;
    setPortfolioLoading(true);
    fetch("/data/portfolio.json")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<PortfolioData>;
      })
      .then((data) => {
        if (!cancelled) {
          setPortfolio(data);
          setPortfolioLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setPortfolioError(err instanceof Error ? err.message : "Failed to load portfolio data");
          setPortfolioLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="max-w-[1440px] mx-auto px-3 sm:px-6 pt-4 pb-10">
      {/* Masthead */}
      <header
        className="rounded-[12px] border px-4 py-3 mb-3.5 flex flex-wrap items-center justify-between gap-3"
        style={{
          background: "var(--cp-card)",
          borderColor: "var(--cp-border)",
          boxShadow: "var(--cp-shadow)",
        }}
      >
        <div className="flex items-center gap-3">
          <div
            className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 text-white"
            style={{ background: "var(--cp-logo-bg)" }}
          >
            <Activity size={19} strokeWidth={2.3} />
          </div>
          <div>
            <div className="text-[18px] font-bold leading-tight tracking-tight" style={{ color: "var(--cp-text)" }}>
              CreditPulse
            </div>
            <div className="text-[12px] font-medium mt-0.5" style={{ color: "var(--cp-muted)" }}>
              Retail Credit Risk, Early-Warning &amp; Profit Decision Engine
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
          >
            {summary.warehouse_audit.warehouse_integrity.master_rows.toLocaleString("en-US")} Total Applications
          </span>
          <span
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
          >
            {summary.meta.test_count.toLocaleString("en-US")} Unseen Test Loans
          </span>
          <span
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
          >
            {summary.meta.test_bad_rate_pct.toFixed(2)}% Base Default Rate
          </span>
          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold inline-flex items-center gap-1.5 cursor-pointer transition-colors hover:opacity-85"
            style={{
              background: "var(--cp-sub-card)",
              borderColor: "var(--cp-border)",
              color: "var(--cp-text)",
            }}
          >
            {dark ? <Sun size={13.5} /> : <Moon size={13.5} />}
            <span className="hidden sm:inline">{dark ? "Light" : "Night"}</span>
          </button>
        </div>
      </header>

      {/* Segmented Navigation Tabs */}
      <nav
        aria-label="Workbench sections"
        className="flex items-center gap-1.5 p-1 rounded-[10px] mb-4 overflow-x-auto cp-scroll"
        style={{ background: "var(--cp-tab-rail)" }}
      >
        {TABS.map(({ key, label, icon: Icon }) => {
          const active = activeTab === key;
          return (
            <button
              key={key}
              type="button"
              onClick={() => setActiveTab(key)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-[7px] text-[13px] font-semibold whitespace-nowrap cursor-pointer transition-all shrink-0"
              style={{
                background: active ? "var(--cp-card)" : "transparent",
                color: active ? "var(--cp-primary)" : "var(--cp-slate)",
                boxShadow: active ? "0 1px 2px rgba(15, 23, 42, 0.12)" : "none",
              }}
            >
              <Icon size={14} />
              <span>{label}</span>
            </button>
          );
        })}
      </nav>

      {portfolioError && (
        <div
          className="rounded-lg border px-4 py-2.5 mb-4 text-[12.5px]"
          style={{
            background: "var(--cp-crimson-bg)",
            borderColor: "var(--cp-crimson-border)",
            color: "var(--cp-crimson)",
          }}
        >
          Could not load full holdout cohort ({portfolioError}). Summary tabs still work normally.
        </div>
      )}

      {/* Active Tab View */}
      <main>
        {activeTab === "mis" && <TabMis summary={summary} dark={dark} />}
        {activeTab === "ews" && (
          <TabEws summary={summary} portfolio={portfolio} portfolioLoading={portfolioLoading && !portfolio} dark={dark} />
        )}
        {activeTab === "cutoff" && (
          <TabCutoff summary={summary} portfolio={portfolio} portfolioLoading={portfolioLoading && !portfolio} dark={dark} />
        )}
        {activeTab === "scorecard" && (
          <TabScorecard summary={summary} portfolio={portfolio} portfolioLoading={portfolioLoading && !portfolio} dark={dark} />
        )}
        {activeTab === "audit" && <TabAudit summary={summary} />}
      </main>

      <footer
        className="mt-8 pt-4 border-t flex flex-wrap items-center justify-between gap-2 text-[11.5px]"
        style={{ borderColor: "var(--cp-border)", color: "var(--cp-muted)" }}
      >
        <span>CreditPulse · Calibrated LightGBM + DuckDB SQL Warehouse · Static Edge Build on Vercel</span>
        <span>
          Source:{" "}
          <a
            href="https://github.com/Garvitk001/CreditPulse"
            target="_blank"
            rel="noreferrer"
            className="underline hover:opacity-80"
          >
            GitHub
          </a>{" "}
          · Also live on{" "}
          <a
            href="https://creditpulseapp.streamlit.app/"
            target="_blank"
            rel="noreferrer"
            className="underline hover:opacity-80"
          >
            Streamlit Cloud
          </a>
        </span>
      </footer>
    </div>
  );
}
