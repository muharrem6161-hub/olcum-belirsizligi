"""Grafik ve rapor üretimi."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

from .gum import UncertaintyBudget, _scale_for, format_result, format_si
from .monte_carlo import MonteCarloResult, ValidationResult


def plot_gum_vs_mcm(budget: UncertaintyBudget, mc: MonteCarloResult, path: str | Path,
                    title: str = "") -> Path:
    """Monte Carlo histogramını GUM'un varsaydığı dağılımla karşılaştırır."""
    unit = budget.output_unit
    y, uc = budget.output_value, budget.combined_uncertainty
    U = budget.expanded_uncertainty(mc.p)
    # Eksende okunaklı bir SI öneki seç (ör. µV)
    factor, prefix = _scale_for(unit, uc * 10)
    s = 1 / factor

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(mc.samples * s, bins=200, density=True, color="#9FE1CB",
            edgecolor="none", label="Monte Carlo (JCGM 101)")

    x = np.linspace(y - 5 * uc, y + 5 * uc, 600)
    nu = budget.effective_dof
    pdf = stats.norm.pdf(x, y, uc) if math.isinf(nu) else stats.t.pdf((x - y) / uc, nu) / uc
    ax.plot(x * s, pdf / s, color="#534AB7", lw=2, label="GUM (JCGM 100)")

    for v in (y - U, y + U):
        ax.axvline(v * s, color="#534AB7", ls="--", lw=1.2)
    for v in mc.interval:
        ax.axvline(v * s, color="#0F6E56", ls="-", lw=1.2)

    ax.plot([], [], color="#534AB7", ls="--", label=f"GUM aralığı (±U, p≈{100 * mc.p:.0f} %)")
    ax.plot([], [], color="#0F6E56", ls="-", label="Monte Carlo aralığı")
    ax.set_xlabel(f"{budget.output_symbol} ({prefix}{unit})" if unit else budget.output_symbol)
    ax.set_ylabel("Olasılık yoğunluğu")
    ax.set_title(title or f"{budget.output_symbol} için GUM ve Monte Carlo karşılaştırması")
    ax.legend(fontsize=8, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def markdown_report(budget: UncertaintyBudget, title: str, mc: MonteCarloResult | None = None,
                    validation: ValidationResult | None = None, notes: str = "",
                    figure: str | None = None) -> str:
    """Bütçe, Monte Carlo sonucu ve doğrulamayı içeren Markdown raporu."""
    unit = budget.output_unit
    p = mc.p if mc else 0.9545
    lines = [f"# {title}", "", f"Tarih: {date.today().isoformat()}", ""]
    if notes:
        lines += [notes, ""]
    lines += ["## GUM belirsizlik bütçesi", "", budget.to_markdown(p), ""]
    if mc is not None:
        lo, hi = mc.interval
        lines += [
            "## Monte Carlo sonucu",
            "",
            f"- Deneme sayısı: {len(mc.samples):,}".replace(",", "."),
            f"- Ortalama: {format_si(mc.mean, unit, 6)}",
            f"- Standart belirsizlik: {format_si(mc.std, unit)}",
            f"- %{100 * p:.2f} kapsam aralığı: [{format_si(lo, unit, 5)}, {format_si(hi, unit, 5)}]",
            "",
        ]
    if validation is not None:
        verdict = "GEÇTİ ✅" if validation.passed else "GEÇMEDİ ⚠️"
        lines += [
            "## GUM doğrulaması (JCGM 101, Bölüm 8)",
            "",
            f"- Alt uç farkı: {format_si(validation.d_low, unit)}",
            f"- Üst uç farkı: {format_si(validation.d_high, unit)}",
            f"- Tolerans δ: {format_si(validation.tolerance, unit)}",
            f"- Sonuç: **{verdict}**",
            "",
        ]
    if figure:
        lines += [f"![GUM ve Monte Carlo karşılaştırması]({figure})", ""]
    lines += ["## Sonuç", "", f"**{format_result(budget.output_symbol, budget.output_value, budget.expanded_uncertainty(p), unit)}**",
              f"(k = {budget.coverage_factor(p):.2f}, p ≈ %{100 * p:.0f})", ""]
    return "\n".join(lines)
