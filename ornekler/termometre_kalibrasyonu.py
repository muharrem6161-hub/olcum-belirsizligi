"""Örnek 2: GUM'un yetersiz kaldığı bir durum, baskın dikdörtgen dağılım.

Senaryo
-------
0,1 °C çözünürlüklü dijital bir termometre, sıcaklığı kararlı bir banyoda
referans termometreyle (SPRT) karşılaştırılarak kalibre edilir. Termometrenin
düzeltme değeri (C) aranır:

    C = T_ref + dT_hom - (T_ind + dT_res)

Burada çözünürlükten gelen belirsizlik (dikdörtgen dağılım) baskındır.
GUM, çıktının normal dağılımlı olduğunu varsayıp k ≈ 2 kullanır; fakat gerçek
dağılım daha "basık" olduğu için GUM aralığı gereğinden geniş çıkar.
Monte Carlo yöntemi bu durumu yakalar. Bu, JCGM 101'in neden var olduğunu
gösteren klasik bir örnektir.

Çalıştırma:  python ornekler/termometre_kalibrasyonu.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from belirsizlik import InputQuantity, UncertaintyBudget, run_monte_carlo, validate_gum
from belirsizlik.rapor import markdown_report, plot_gum_vs_mcm


def model(T_ref, dT_hom, T_ind, dT_res):
    return T_ref + dT_hom - (T_ind + dT_res)


def main() -> None:
    readings = [25.0, 25.0, 25.0, 25.0, 25.0, 25.0, 25.0, 25.0, 25.0, 25.1,
                25.0, 25.0, 25.0, 25.0, 25.0, 25.1, 25.0, 25.0, 25.0, 25.0]
    quantities = [
        InputQuantity.from_certificate("T_ref", 25.032, 0.010, k=2,
                                       description="Referans termometre (SPRT)", unit="°C"),
        InputQuantity.rectangular("dT_hom", 0.0, 0.010, "Banyo homojenliği", unit="°C"),
        InputQuantity.type_a("T_ind", readings, "Termometre okuması", unit="°C"),
        InputQuantity.resolution("dT_res", 0.1, description="Termometre çözünürlüğü", unit="°C"),
    ]

    budget = UncertaintyBudget(model, quantities, output_symbol="C", output_unit="°C")
    print("GUM BELİRSİZLİK BÜTÇESİ")
    print(budget.to_text())

    mc = run_monte_carlo(model, quantities, trials=1_000_000, seed=1)
    check = validate_gum(budget, mc)
    y, U = budget.output_value, budget.expanded_uncertainty()
    lo, hi = mc.interval
    print("\nKARŞILAŞTIRMA (p ≈ %95,45)")
    print(f"GUM aralığı         : [{y - U:+.4f}, {y + U:+.4f}] °C  (genişlik {2 * U:.4f})")
    print(f"Monte Carlo aralığı : [{lo:+.4f}, {hi:+.4f}] °C  (genişlik {hi - lo:.4f})")
    print(f"GUM doğrulaması     : {'GEÇTİ' if check.passed else 'GEÇMEDİ'} "
          f"(tolerans {check.tolerance:.4f} °C)")
    if not check.passed:
        print("→ Bu modelde Monte Carlo sonucu raporlanmalıdır.")

    out = Path("ciktilar")
    fig = plot_gum_vs_mcm(budget, mc, out / "termometre_kalibrasyonu.png",
                          title="Termometre kalibrasyonu: baskın dikdörtgen dağılım")
    report = markdown_report(budget, "Dijital termometre kalibrasyonu (25 °C)", mc, check,
                             figure=fig.name)
    (out / "termometre_kalibrasyonu.md").write_text(report, encoding="utf-8")
    print(f"\nRapor ve grafik '{out}/' klasörüne kaydedildi.")


if __name__ == "__main__":
    main()
