"""Monte Carlo ile belirsizlik yayılımı (JCGM 101:2008, GUM Ek 1).

GUM yöntemi modeli doğrusallaştırır ve çıktının normal (veya t) dağılımlı
olduğunu varsayar. Monte Carlo yöntemi ise her girişten rastgele örnekler
çekip modeli doğrudan çalıştırır; böylece doğrusal olmayan modellerde veya
baskın dikdörtgen dağılım olduğunda daha gerçekçi sonuç verir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

from .gum import DIVISORS, InputQuantity, UncertaintyBudget


@dataclass
class MonteCarloResult:
    samples: np.ndarray
    p: float = 0.9545

    @property
    def mean(self) -> float:
        return float(np.mean(self.samples))

    @property
    def std(self) -> float:
        """Çıktının standart belirsizliği (örneklerin standart sapması)."""
        return float(np.std(self.samples, ddof=1))

    @property
    def interval(self) -> tuple[float, float]:
        """Olasılık açısından simetrik kapsam aralığı."""
        lo, hi = np.quantile(self.samples, [(1 - self.p) / 2, (1 + self.p) / 2])
        return float(lo), float(hi)

    @property
    def shortest_interval(self) -> tuple[float, float]:
        """En kısa kapsam aralığı (asimetrik dağılımlarda daha anlamlıdır)."""
        s = np.sort(self.samples)
        m = len(s)
        q = int(self.p * m + 0.5)
        widths = s[q:] - s[: m - q]
        i = int(np.argmin(widths))
        return float(s[i]), float(s[i + q])


@dataclass
class ValidationResult:
    """GUM sonucunun Monte Carlo ile doğrulanması (JCGM 101, Bölüm 8)."""

    d_low: float
    d_high: float
    tolerance: float
    passed: bool


def sample_quantity(q: InputQuantity, n: int, rng: np.random.Generator) -> np.ndarray:
    """Bir giriş büyüklüğünün dağılımından n örnek üretir."""
    if q.distribution == "normal":
        if math.isfinite(q.dof):
            # A tipi değerlendirme: ölçeklenmiş ve kaydırılmış t dağılımı
            return q.value + q.standard_uncertainty * rng.standard_t(q.dof, n)
        return q.value + q.standard_uncertainty * rng.standard_normal(n)

    a = q.half_width if q.half_width is not None else q.standard_uncertainty * DIVISORS[q.distribution]
    if q.distribution == "rectangular":
        return rng.uniform(q.value - a, q.value + a, n)
    if q.distribution == "triangular":
        return rng.triangular(q.value - a, q.value, q.value + a, n)
    if q.distribution == "u-shaped":
        return q.value + a * np.sin(2 * np.pi * rng.random(n))
    raise ValueError(f"Desteklenmeyen dağılım: {q.distribution}")


def run_monte_carlo(model: Callable[..., np.ndarray], quantities: Sequence[InputQuantity],
                    trials: int = 1_000_000, p: float = 0.9545,
                    seed: int | None = None) -> MonteCarloResult:
    """Modeli ``trials`` kez rastgele girişlerle çalıştırır."""
    if trials < 1000:
        raise ValueError("Güvenilir sonuç için en az 1000 deneme önerilir")
    rng = np.random.default_rng(seed)
    samples = {q.symbol: sample_quantity(q, trials, rng) for q in quantities}
    y = np.asarray(model(**samples), dtype=float)
    if y.shape != (trials,):
        raise ValueError("Model fonksiyonu numpy dizileriyle eleman bazında çalışmalıdır")
    return MonteCarloResult(y, p)


def validate_gum(budget: UncertaintyBudget, mc: MonteCarloResult) -> ValidationResult:
    """GUM aralığının Monte Carlo aralığıyla uyumlu olup olmadığını kontrol eder.

    Sayısal tolerans δ, uc'nin iki anlamlı basamağına göre belirlenir
    (uc = c × 10^l ise δ = 0.5 × 10^l). Her iki uçtaki fark δ'dan küçükse
    GUM sonucu geçerli kabul edilir.
    """
    uc = budget.combined_uncertainty
    y = budget.output_value
    U = budget.expanded_uncertainty(mc.p)
    lo, hi = mc.interval
    exponent = math.floor(math.log10(uc)) - 1 if uc > 0 else 0
    tolerance = 0.5 * 10.0 ** exponent
    d_low = abs(y - U - lo)
    d_high = abs(y + U - hi)
    return ValidationResult(d_low, d_high, tolerance, d_low <= tolerance and d_high <= tolerance)
