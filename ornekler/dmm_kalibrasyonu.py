"""Örnek 1: Dijital multimetrenin 10 V DC noktasında kalibrasyonu.

Senaryo
-------
Bir kalibratör multimetreye 10 V uygular. Multimetreden 10 okuma alınır.
Bulunmak istenen, multimetrenin bu noktadaki hatasıdır (E):

    E = V_ind + dV_res + dV_sic - (V_ref + dV_kayma)

    V_ind    : Multimetre okumalarının ortalaması (A tipi)
    V_ref    : Kalibratör çıkışı, sertifikadan U = 20 µV (k = 2)
    dV_kayma : Kalibratörün son kalibrasyondan beri kayması, ±15 µV (dikdörtgen)
    dV_res   : Multimetre çözünürlüğü, 1 µV (dikdörtgen)
    dV_sic   : Ortam sıcaklığı etkisi, ±5 µV (dikdörtgen)

Çalıştırma:  python ornekler/dmm_kalibrasyonu.py
Gerçek cihazla:  python ornekler/dmm_kalibrasyonu.py --cihaz "GPIB0::22::INSTR"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from belirsizlik import (InputQuantity, UncertaintyBudget, open_instrument,
                         run_monte_carlo, take_readings, validate_gum)
from belirsizlik.gum import format_si
from belirsizlik.rapor import markdown_report, plot_gum_vs_mcm


def model(V_ind, V_ref, dV_kayma, dV_res, dV_sic):
    """Ölçüm modeli: multimetrenin hatası."""
    return V_ind + dV_res + dV_sic - (V_ref + dV_kayma)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cihaz", help="PyVISA adresi (verilmezse simüle cihaz kullanılır)")
    parser.add_argument("--okuma", type=int, default=10, help="Okuma sayısı")
    parser.add_argument("--cikti", default="ciktilar", help="Çıktı klasörü")
    parser.add_argument("--tohum", type=int, default=42, help="Tekrarlanabilirlik için rastgele tohum")
    args = parser.parse_args()

    # 1) Cihazdan okuma al
    dmm = open_instrument(args.cihaz, seed=args.tohum)
    print(f"Cihaz: {dmm.query('*IDN?')}")
    readings = take_readings(dmm, args.okuma)
    dmm.close()
    print(f"{len(readings)} okuma alındı: " + ", ".join(f"{r:.6f}" for r in readings) + " V\n")

    # 2) Giriş büyüklükleri
    quantities = [
        InputQuantity.type_a("V_ind", readings, "Multimetre okuması", unit="V"),
        InputQuantity.from_certificate("V_ref", 10.0, 20e-6, k=2,
                                       description="Kalibratör (sertifika)", unit="V"),
        InputQuantity.rectangular("dV_kayma", 0.0, 15e-6, "Kalibratör kayması", unit="V"),
        InputQuantity.resolution("dV_res", 1e-6, description="DMM çözünürlüğü", unit="V"),
        InputQuantity.rectangular("dV_sic", 0.0, 5e-6, "Sıcaklık etkisi", unit="V"),
    ]

    # 3) GUM bütçesi
    budget = UncertaintyBudget(model, quantities, output_symbol="E", output_unit="V")
    print("GUM BELİRSİZLİK BÜTÇESİ")
    print(budget.to_text())

    # 4) Monte Carlo doğrulaması
    mc = run_monte_carlo(model, quantities, trials=1_000_000, seed=args.tohum)
    check = validate_gum(budget, mc)
    lo, hi = mc.interval
    print("\nMONTE CARLO (1.000.000 deneme)")
    print(f"Standart belirsizlik: {format_si(mc.std, 'V')}")
    print(f"%95,45 kapsam aralığı: [{format_si(lo, 'V')}, {format_si(hi, 'V')}]")
    print(f"GUM doğrulaması: {'GEÇTİ' if check.passed else 'GEÇMEDİ'} "
          f"(farklar {format_si(check.d_low, 'V')} / {format_si(check.d_high, 'V')}, "
          f"tolerans {format_si(check.tolerance, 'V')})")

    # 5) Rapor ve grafik
    out = Path(args.cikti)
    fig = plot_gum_vs_mcm(budget, mc, out / "dmm_kalibrasyonu.png",
                          title="DMM 10 V kalibrasyonu: GUM ve Monte Carlo")
    report = markdown_report(budget, "DMM 10 V DC kalibrasyonu", mc, check,
                             notes=f"Cihaz: {args.cihaz or 'Simüle multimetre (gerçek cihaz bağlı değil)'}", figure=fig.name)
    (out / "dmm_kalibrasyonu.md").write_text(report, encoding="utf-8")
    print(f"\nRapor ve grafik '{out}/' klasörüne kaydedildi.")


if __name__ == "__main__":
    main()
