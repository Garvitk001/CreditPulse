"""Banking Expected Loss, Contract-Aware EAD, and Unit-Economics Cutoff Simulator."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_contract_ead(
    df: pd.DataFrame,
    ccf: float = 0.65,
    ead_mode: str = "contract_aware",
) -> np.ndarray:
    """Compute Exposure at Default (EAD) cleanly without missing-card-history zeroing.

    In Home Credit underwriting, 100% of applicants have AMT_CREDIT populated:
    - Cash loans (~90.5%): Term loan principal => EAD = AMT_CREDIT
    - Revolving loans (~9.5%): Requested credit line => EAD = ccf * AMT_CREDIT
    """
    amt_credit = df["AMT_CREDIT"].to_numpy(dtype=float)
    if ead_mode == "flat_principal":
        return amt_credit

    is_revolving = (df["NAME_CONTRACT_TYPE"] == "Revolving loans").to_numpy()
    return np.where(is_revolving, ccf * amt_credit, amt_credit)


def compute_breakeven_pd(
    yield_pct: float,
    cof_pct: float,
    lgd_pct: float,
    ops_cost: float,
    mean_ead: float,
) -> float:
    """Calculate analytical break-even PD where marginal expected profit equals zero."""
    spread = (yield_pct - cof_pct) / 100.0
    lgd = lgd_pct / 100.0
    ops_ratio = ops_cost / max(mean_ead, 1.0)
    denom = spread + lgd
    if denom <= 0:
        return 0.0
    return float(np.clip((spread - ops_ratio) / denom, 0.0, 1.0))


def evaluate_cutoff(
    pd_scores: np.ndarray,
    y_true: np.ndarray,
    ead: np.ndarray,
    cutoff: float,
    yield_pct: float = 18.0,
    cof_pct: float = 8.0,
    lgd_pct: float = 70.0,
    ops_cost: float = 1500.0,
) -> dict[str, float]:
    """Compute portfolio KPIs and Expected Net Contribution at a single PD cutoff."""
    approved = pd_scores <= cutoff
    n_total = len(pd_scores)
    n_approved = int(approved.sum())

    if n_approved == 0:
        return {
            "cutoff": cutoff,
            "approved_count": 0,
            "approval_rate_pct": 0.0,
            "approved_bad_rate_pct": 0.0,
            "total_ead": 0.0,
            "expected_loss": 0.0,
            "realized_loss_proxy": 0.0,
            "net_expected_profit": 0.0,
            "realized_net_profit": 0.0,
        }

    spread = (yield_pct - cof_pct) / 100.0
    lgd = lgd_pct / 100.0

    p = pd_scores[approved]
    e = ead[approved]
    y = y_true[approved]

    expected_loss = float(np.sum(p * lgd * e))
    expected_revenue = float(np.sum((1.0 - p) * spread * e))
    total_ops = float(n_approved * ops_cost)
    net_profit = expected_revenue - expected_loss - total_ops
    realized_loss = float(np.sum(y * lgd * e))
    realized_revenue = float(np.sum((1.0 - y) * spread * e))
    realized_net_profit = realized_revenue - realized_loss - total_ops

    return {
        "cutoff": round(float(cutoff), 4),
        "approved_count": n_approved,
        "approval_rate_pct": round(100.0 * n_approved / n_total, 2),
        "approved_bad_rate_pct": round(100.0 * float(y.mean()), 2),
        "total_ead": float(np.sum(e)),
        "expected_loss": expected_loss,
        "realized_loss_proxy": realized_loss,
        "net_expected_profit": net_profit,
        "realized_net_profit": realized_net_profit,
    }


def simulate_cutoff_curve(
    df: pd.DataFrame,
    pd_col: str = "pd_calibrated",
    yield_pct: float = 18.0,
    cof_pct: float = 8.0,
    lgd_pct: float = 70.0,
    ops_cost: float = 1500.0,
    ccf: float = 0.65,
    ead_mode: str = "contract_aware",
    cutoffs: np.ndarray | None = None,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Sweep PD cutoffs and identify the exact profit-maximizing approval threshold."""
    if cutoffs is None:
        cutoffs = np.concatenate([[0.0], np.round(np.linspace(0.02, 0.35, 67), 4)])

    pd_scores = df[pd_col].to_numpy(dtype=float)
    y_true = df["TARGET"].to_numpy(dtype=float)
    ead = compute_contract_ead(df, ccf=ccf, ead_mode=ead_mode)

    rows = [
        evaluate_cutoff(
            pd_scores=pd_scores,
            y_true=y_true,
            ead=ead,
            cutoff=float(c),
            yield_pct=yield_pct,
            cof_pct=cof_pct,
            lgd_pct=lgd_pct,
            ops_cost=ops_cost,
        )
        for c in cutoffs
    ]
    curve_df = pd.DataFrame(rows)
    best_idx = int(curve_df["net_expected_profit"].idxmax())
    optimal = curve_df.loc[best_idx].to_dict()
    optimal["breakeven_pd"] = compute_breakeven_pd(
        yield_pct=yield_pct,
        cof_pct=cof_pct,
        lgd_pct=lgd_pct,
        ops_cost=ops_cost,
        mean_ead=float(np.mean(ead)),
    )
    return curve_df, optimal
