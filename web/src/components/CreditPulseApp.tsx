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
  { key: "audit", label: "Methodology & Audit", icon: ShieldCheck },
];

const THEME_KEY = "cp_theme";
const HAS_LIVE_API = Boolean((process.env.NEXT_PUBLIC_API_URL ?? "").trim());

export function CreditPulseApp({ summary }: { summary: SummaryData }) {
  const [activeTab, setActiveTab] = useState<TabKey>("mis");
  const [dark, setDark] = useState<boolean>(false);
  const [portfolio, setPortfolio] = useState<PortfolioData | null>(null);
  const [portfolioLoading, setPortfolioLoading] = useState<boolean>(false);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(THEME_KEY);
      if (saved === "dark") setDark(true);
      else if (saved === "light") setDark(false);
      else if (window.matchMedia?.("(prefers-color-scheme: dark)").matches) setDark(true);
    } catch {
      // Ignore storage access errors in restricted browsing contexts.
    }
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) root.classList.add("dark");
    else root.classList.remove("dark");
  }, [dark]);

  const toggleTheme = () => {
    setDark((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(THEME_KEY, next ? "dark" : "light");
      } catch {
        // Ignore storage write errors.
      }
      return next;
    });
  };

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
              Retail Credit Risk, Early-Warning &amp; Cutoff Decision Workbench
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
          >
            {summary.warehouse_audit.warehouse_integrity.master_rows.toLocaleString("en-US")} Applications
          </span>
          <span
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
          >
            {summary.meta.test_count.toLocaleString("en-US")} Holdout Loans
          </span>
          <span
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold tabular-nums"
            style={{ background: "var(--cp-sub-card)", borderColor: "var(--cp-border)", color: "var(--cp-slate)" }}
          >
            {summary.meta.test_bad_rate_pct.toFixed(2)}% Base Default
          </span>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            className="rounded-md border px-2.5 py-1 text-[11.5px] font-semibold inline-flex items-center gap-1.5 cursor-pointer transition-colors hover:opacity-85"
            style={{
              background: "var(--cp-sub-card)",
              borderColor: "var(--cp-border)",
              color: "var(--cp-text)",
            }}
          >
            {dark ? <Sun size={13.5} /> : <Moon size={13.5} />}
            <span className="hidden sm:inline">{dark ? "Light" : "Dark"}</span>
          </button>
        </div>
      </header>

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
          Could not load holdout portfolio ({portfolioError}). Summary metrics on Tab 1 and Tab 5 remain available.
        </div>
      )}

      <main>
        {activeTab === "mis" && <TabMis summary={summary} dark={dark} />}
        {activeTab === "ews" && (
          <TabEws
            summary={summary}
            portfolio={portfolio}
            portfolioLoading={portfolioLoading && !portfolio}
            portfolioError={portfolioError}
            dark={dark}
          />
        )}
        {activeTab === "cutoff" && (
          <TabCutoff
            summary={summary}
            portfolio={portfolio}
            portfolioLoading={portfolioLoading && !portfolio}
            portfolioError={portfolioError}
            dark={dark}
          />
        )}
        {activeTab === "scorecard" && (
          <TabScorecard
            summary={summary}
            portfolio={portfolio}
            portfolioLoading={portfolioLoading && !portfolio}
            portfolioError={portfolioError}
            dark={dark}
          />
        )}
        {activeTab === "audit" && <TabAudit summary={summary} />}
      </main>

      <footer
        className="mt-8 pt-4 border-t flex flex-wrap items-center justify-between gap-2 text-[11.5px]"
        style={{ borderColor: "var(--cp-border)", color: "var(--cp-muted)" }}
      >
        <span>
          CreditPulse | Next.js on Vercel{HAS_LIVE_API ? " + FastAPI LightGBM/SHAP on Render" : ""} | Public demo (no auth)
        </span>
        <span>
          <a
            href="https://github.com/Garvitk001/CreditPulse"
            target="_blank"
            rel="noreferrer"
            className="underline hover:opacity-80"
          >
            GitHub
          </a>{" "}
          |{" "}
          <a
            href="https://creditpulseapp.streamlit.app/"
            target="_blank"
            rel="noreferrer"
            className="underline hover:opacity-80"
          >
            Streamlit version
          </a>
        </span>
      </footer>
    </div>
  );
}
