"""Cached read-only artifact loaders with mtime cache-busting for the Streamlit dashboard."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ROOT_DIR / "data" / "artifacts"


@st.cache_data(show_spinner=False)
def _read_parquet_cached(path_str: str, mtime: float) -> pd.DataFrame:
    return pd.read_parquet(path_str)


@st.cache_data(show_spinner=False)
def _read_json_cached(path_str: str, mtime: float) -> dict:
    return json.loads(Path(path_str).read_text(encoding="utf-8"))


def load_scored_portfolio() -> pd.DataFrame:
    p = ARTIFACTS_DIR / "scored_portfolio.parquet"
    return _read_parquet_cached(str(p), p.stat().st_mtime)


def load_model_metrics() -> dict:
    p = ARTIFACTS_DIR / "model_metrics.json"
    return _read_json_cached(str(p), p.stat().st_mtime)


def load_warehouse_audit() -> dict:
    p = ARTIFACTS_DIR / "warehouse_audit.json"
    return _read_json_cached(str(p), p.stat().st_mtime)


def load_table(name: str) -> pd.DataFrame:
    p = ARTIFACTS_DIR / f"{name}.parquet"
    return _read_parquet_cached(str(p), p.stat().st_mtime)
