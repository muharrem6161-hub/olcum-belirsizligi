"""GUM (JCGM 100:2008) yöntemine göre belirsizlik bütçesi.

Temel fikir:
    Y = f(X1, X2, ..., Xn) modelindeki her giriş büyüklüğünün standart
    belirsizliği u(xi), duyarlılık katsayısı ci = df/dxi ile çarpılır ve
    katkılar kareleri toplamının karekökü olarak birleştirilir:

        uc(y) = sqrt( sum( (ci * u(xi))^2 ) )

    Genişletilmiş belirsizlik U = k * uc(y) olup k, Welch-Satterthwaite
    formülüyle bulunan etkin serbestlik derecesinden hesaplanır.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Callable, Sequence

from scipy import stats

# Dağılım tipine göre yarı genişlikten standart belirsizliğe geçiş bölenleri
DIVISORS = {
    "normal": 1.0,
    "rectangular": math.sqrt(3),
    "triangular": math.sqrt(6),
    "u-shaped": math.sqrt(2),
}

DISTRIBUTION_NAMES_TR = {
    "normal": "Normal",
    "rectangular": "Dikdörtgen",
    "triangular": "Üçgen",
    "u-shaped": "U-biçimli",
}


@dataclass
class InputQuantity:
    """Ölçüm modelindeki bir giriş büyüklüğü (Xi).

    Doğrudan oluşturmak yerine ``type_a``, ``from_certificate``,
    ``rectangular`` gibi yardımcı sınıf metotlarını kullanmak daha kolaydır.
    """

    symbol: str
    value: float
    standard_uncertainty: float
    description: str = ""
    unit: str = ""
    distribution: str = "normal"
    dof: float = math.inf
    sensitivity: float | None = None
    half_width: float | None = None
    kind: str = "B"

    def __post_init__(self) -> None:
        if self.distribution not in DIVISORS:
            raise ValueError(
                f"Bilinmeyen dağılım: {self.distribution!r}. "
                f"Geçerli seçenekler: {', '.join(DIVISORS)}"
            )
        if self.standard_uncertainty < 0:
            raise ValueError("Standart belirsizlik negatif olamaz")
        if self.dof <= 0:
            raise ValueError("Serbestlik derecesi pozitif olmalıdır")
        if not self.symbol.isidentifier():
            raise ValueError(
                f"Sembol {self.symbol!r} geçerli bir Python adı olmalıdır "
                "(model fonksiyonunda parametre adı olarak kullanılır)"
            )

    # ---- A tipi değerlendirme ---------------------------------------------
    @classmethod
    def type_a(cls, symbol: str, readings: Sequence[float], description: str = "",
               unit: str = "", sensitivity: float | None = None) -> "InputQuantity":
        """Tekrarlı okumalardan A tipi değerlendirme.

        Değer okumaların ortalaması, standart belirsizlik ise ortalamanın
        deneysel standart sapmasıdır: u = s / sqrt(n), serbestlik derecesi n - 1.
        """
        data = [float(x) for x in readings]
        n = len(data)
        if n < 2:
            raise ValueError("A tipi değerlendirme için en az 2 okuma gerekir")
        mean = statistics.fmean(data)
        s = statistics.stdev(data)
        return cls(symbol, mean, s / math.sqrt(n), description, unit,
                   "normal", n - 1, sensitivity, kind="A")

    # ---- B tipi değerlendirmeler ------------------------------------------
    @classmethod
    def from_certificate(cls, symbol: str, value: float, expanded_uncertainty: float,
                         k: float = 2.0, description: str = "", unit: str = "",
                         sensitivity: float | None = None) -> "InputQuantity":
        """Kalibrasyon sertifikasındaki genişletilmiş belirsizlikten: u = U / k."""
        return cls(symbol, value, expanded_uncertainty / k, description, unit,
                   "normal", math.inf, sensitivity)

    @classmethod
    def rectangular(cls, symbol: str, value: float, half_width: float,
                    description: str = "", unit: str = "",
                    sensitivity: float | None = None) -> "InputQuantity":
        """±a sınırları içinde eşit olasılıklı değer: u = a / sqrt(3)."""
        return cls(symbol, value, half_width / DIVISORS["rectangular"], description,
                   unit, "rectangular", math.inf, sensitivity, half_width)

    @classmethod
    def triangular(cls, symbol: str, value: float, half_width: float,
                   description: str = "", unit: str = "",
                   sensitivity: float | None = None) -> "InputQuantity":
        """Merkeze yakın değerlerin daha olası olduğu durum: u = a / sqrt(6)."""
        return cls(symbol, value, half_width / DIVISORS["triangular"], description,
                   unit, "triangular", math.inf, sensitivity, half_width)

    @classmethod
    def u_shaped(cls, symbol: str, value: float, half_width: float,
                 description: str = "", unit: str = "",
                 sensitivity: float | None = None) -> "InputQuantity":
        """Sınırlara yakın değerlerin daha olası olduğu durum: u = a / sqrt(2)."""
        return cls(symbol, value, half_width / DIVISORS["u-shaped"], description,
                   unit, "u-shaped", math.inf, sensitivity, half_width)

    @classmethod
    def resolution(cls, symbol: str, resolution: float, value: float = 0.0,
                   description: str = "Çözünürlük", unit: str = "",
                   sensitivity: float | None = None) -> "InputQuantity":
        """Gösterge çözünürlüğü: yarı genişliği çözünürlüğün yarısı olan dikdörtgen dağılım."""
        return cls.rectangular(symbol, value, resolution / 2, description, unit, sensitivity)


@dataclass
class BudgetRow:
    """Bütçe tablosundaki bir satır."""

    symbol: str
    description: str
    kind: str
    distribution: str
    value: float
    unit: str
    standard_uncertainty: float
    sensitivity: float
    contribution: float
    dof: float
    percent: float


class UncertaintyBudget:
    """Bir ölçüm modeli için GUM belirsizlik bütçesi.

    Parametreler
    ------------
    model:
        Giriş büyüklüklerini sembol adlarıyla anahtar kelime argümanı olarak
        alan fonksiyon. Monte Carlo için numpy dizileriyle de çalışmalıdır.
    quantities:
        Giriş büyüklükleri listesi.
    output_symbol, output_unit:
        Çıkış büyüklüğünün adı ve birimi (raporlarda kullanılır).
    """

    def __init__(self, model: Callable[..., float], quantities: Sequence[InputQuantity],
                 output_symbol: str = "Y", output_unit: str = "") -> None:
        symbols = [q.symbol for q in quantities]
        if len(symbols) != len(set(symbols)):
            raise ValueError("Giriş büyüklüklerinin sembolleri benzersiz olmalıdır")
        if not quantities:
            raise ValueError("En az bir giriş büyüklüğü gerekir")
        self.model = model
        self.quantities = list(quantities)
        self.output_symbol = output_symbol
        self.output_unit = output_unit
        self.sensitivities = {q.symbol: self._sensitivity(q) for q in self.quantities}

    # ---- Temel hesaplar ---------------------------------------------------
    @property
    def values(self) -> dict[str, float]:
        return {q.symbol: q.value for q in self.quantities}

    @property
    def output_value(self) -> float:
        return float(self.model(**self.values))

    def _sensitivity(self, q: InputQuantity) -> float:
        """Duyarlılık katsayısı: verilmişse onu, yoksa merkezi farkla sayısal türev."""
        if q.sensitivity is not None:
            return float(q.sensitivity)
        h = q.standard_uncertainty * 1e-3
        if h == 0:
            h = max(abs(q.value), 1.0) * 1e-6
        up, down = self.values, self.values
        up[q.symbol] = q.value + h
        down[q.symbol] = q.value - h
        return (float(self.model(**up)) - float(self.model(**down))) / (2 * h)

    @property
    def contributions(self) -> dict[str, float]:
        """Her girişin çıktıya belirsizlik katkısı: ui(y) = |ci| * u(xi)."""
        return {q.symbol: abs(self.sensitivities[q.symbol]) * q.standard_uncertainty
                for q in self.quantities}

    @property
    def combined_uncertainty(self) -> float:
        """Birleşik standart belirsizlik uc(y)."""
        return math.sqrt(sum(c ** 2 for c in self.contributions.values()))

    @property
    def effective_dof(self) -> float:
        """Welch-Satterthwaite etkin serbestlik derecesi."""
        uc = self.combined_uncertainty
        if uc == 0:
            return math.inf
        contrib = self.contributions
        denominator = sum(contrib[q.symbol] ** 4 / q.dof
                          for q in self.quantities if math.isfinite(q.dof))
        return math.inf if denominator == 0 else uc ** 4 / denominator

    def coverage_factor(self, p: float = 0.9545) -> float:
        """p kapsam olasılığı için kapsam faktörü k (t dağılımından)."""
        if not 0 < p < 1:
            raise ValueError("Kapsam olasılığı 0 ile 1 arasında olmalıdır")
        nu = self.effective_dof
        q = (1 + p) / 2
        return float(stats.norm.ppf(q) if math.isinf(nu) else stats.t.ppf(q, nu))

    def expanded_uncertainty(self, p: float = 0.9545) -> float:
        """Genişletilmiş belirsizlik U = k * uc(y)."""
        return self.coverage_factor(p) * self.combined_uncertainty

    # ---- Raporlama --------------------------------------------------------
    def rows(self) -> list[BudgetRow]:
        uc2 = self.combined_uncertainty ** 2
        contrib = self.contributions
        return [
            BudgetRow(
                symbol=q.symbol,
                description=q.description,
                kind=q.kind,
                distribution=DISTRIBUTION_NAMES_TR[q.distribution],
                value=q.value,
                unit=q.unit,
                standard_uncertainty=q.standard_uncertainty,
                sensitivity=self.sensitivities[q.symbol],
                contribution=contrib[q.symbol],
                dof=q.dof,
                percent=100 * contrib[q.symbol] ** 2 / uc2 if uc2 else 0.0,
            )
            for q in self.quantities
        ]

    def _table_cells(self) -> tuple[list[str], list[list[str]]]:
        header = ["Sembol", "Açıklama", "Tip", "Dağılım", "Değer",
                  "u(xi)", "ci", "ui(y)", "νi", "Katkı %"]
        body = []
        for r in self.rows():
            body.append([
                r.symbol,
                r.description,
                r.kind,
                r.distribution,
                f"{r.value:.8g} {r.unit}".strip(),
                format_si(r.standard_uncertainty, r.unit),
                f"{r.sensitivity:.4g}",
                format_si(r.contribution, self.output_unit),
                "∞" if math.isinf(r.dof) else f"{r.dof:.0f}",
                f"{r.percent:.1f}",
            ])
        return header, body

    def summary_lines(self, p: float = 0.9545) -> list[str]:
        nu = self.effective_dof
        return [
            f"Birleşik standart belirsizlik uc = {format_si(self.combined_uncertainty, self.output_unit)}",
            f"Etkin serbestlik derecesi νeff = {'∞' if math.isinf(nu) else f'{nu:.1f}'}",
            f"Kapsam faktörü k = {self.coverage_factor(p):.3f} (p ≈ {100 * p:.2f} %)",
            f"Genişletilmiş belirsizlik U = {format_si(self.expanded_uncertainty(p), self.output_unit)}",
            "Sonuç: " + format_result(self.output_symbol, self.output_value,
                                      self.expanded_uncertainty(p), self.output_unit),
        ]

    def to_text(self, p: float = 0.9545) -> str:
        """Konsol için hizalanmış bütçe tablosu."""
        header, body = self._table_cells()
        widths = [max(len(row[i]) for row in [header, *body]) for i in range(len(header))]
        line = "  ".join("-" * w for w in widths)
        fmt = lambda row: "  ".join(c.ljust(w) for c, w in zip(row, widths))
        out = [fmt(header), line, *(fmt(r) for r in body), line]
        out += self.summary_lines(p)
        return "\n".join(out)

    def to_markdown(self, p: float = 0.9545) -> str:
        """Markdown tablosu (GitHub'da veya raporda kullanmak için)."""
        header, body = self._table_cells()
        out = ["| " + " | ".join(header) + " |",
               "|" + "|".join("---" for _ in header) + "|"]
        out += ["| " + " | ".join(row) + " |" for row in body]
        out.append("")
        out += [f"- {s}" for s in self.summary_lines(p)]
        return "\n".join(out)


# ---- Biçimlendirme yardımcıları ------------------------------------------
_PREFIXES = [(1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, ""),
             (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")]


# SI öneki almayan birimler
NO_PREFIX_UNITS = {"°C", "%", "ppm"}


def _scale_for(unit: str, magnitude: float) -> tuple[float, str]:
    """Birim ve büyüklüğe göre (çarpan, önek) döner. Öneksiz birimlerde (1, '')."""
    if not unit or unit in NO_PREFIX_UNITS:
        return 1.0, ""
    return _prefix_for(magnitude)


def _prefix_for(magnitude: float) -> tuple[float, str]:
    for factor, prefix in _PREFIXES:
        if magnitude >= factor:
            return factor, prefix
    return _PREFIXES[-1]


def format_si(x: float, unit: str = "", digits: int = 3) -> str:
    """Sayıyı uygun SI önekiyle yazar: 2.5e-6, 'V' -> '2.5 µV'."""
    if not unit:
        return f"{x:.{digits}g}"
    if x == 0:
        return f"0 {unit}"
    factor, prefix = _scale_for(unit, abs(x))
    return f"{x / factor:.{digits}g} {prefix}{unit}"


def format_result(symbol: str, value: float, expanded_uncertainty: float, unit: str = "") -> str:
    """Sonucu GUM önerisine göre yazar: U iki anlamlı basamağa yukarı yuvarlanır,
    değer de aynı ondalık basamağa yuvarlanır. Örnek: 'E = (52 ± 28) µV'."""
    U = expanded_uncertainty
    if U <= 0 or not math.isfinite(U):
        return f"{symbol} = {value:.8g} {unit}".strip()
    factor, prefix = _scale_for(unit, max(abs(value), U))
    y_s, U_s = value / factor, U / factor
    exponent = math.floor(math.log10(U_s)) - 1          # 2 anlamlı basamağın son basamağı
    step = 10.0 ** exponent
    U_s = math.ceil(round(U_s / step, 9)) * step         # muhafazakâr: yukarı yuvarla
    decimals = max(0, -exponent)
    y_txt, U_txt = f"{y_s:.{decimals}f}", f"{U_s:.{decimals}f}"
    unit_txt = f" {prefix}{unit}" if unit else ""
    return f"{symbol} = ({y_txt} ± {U_txt}){unit_txt}"
