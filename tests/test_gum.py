import math

import pytest

from belirsizlik import InputQuantity, UncertaintyBudget, format_result


def test_dikdortgen_dagilim_standart_belirsizligi():
    q = InputQuantity.rectangular("x", 0.0, half_width=3.0)
    assert q.standard_uncertainty == pytest.approx(3.0 / math.sqrt(3))


def test_ucgen_ve_u_bicimli_dagilim():
    assert InputQuantity.triangular("x", 0, 6.0).standard_uncertainty == pytest.approx(6 / math.sqrt(6))
    assert InputQuantity.u_shaped("x", 0, 2.0).standard_uncertainty == pytest.approx(2 / math.sqrt(2))


def test_cozunurluk_yarim_genislik_kullanir():
    q = InputQuantity.resolution("r", 0.1)
    assert q.half_width == pytest.approx(0.05)
    assert q.standard_uncertainty == pytest.approx(0.05 / math.sqrt(3))


def test_sertifikadan_b_tipi():
    q = InputQuantity.from_certificate("x", 10.0, expanded_uncertainty=0.02, k=2)
    assert q.standard_uncertainty == pytest.approx(0.01)
    assert math.isinf(q.dof)


def test_a_tipi_degerlendirme():
    readings = [10.1, 10.3, 10.2, 10.4, 10.0]
    q = InputQuantity.type_a("x", readings)
    assert q.value == pytest.approx(10.2)
    s = math.sqrt(sum((r - 10.2) ** 2 for r in readings) / 4)
    assert q.standard_uncertainty == pytest.approx(s / math.sqrt(5))
    assert q.dof == 4
    assert q.kind == "A"


def test_a_tipi_tek_okuma_hata_verir():
    with pytest.raises(ValueError):
        InputQuantity.type_a("x", [1.0])


def test_gecersiz_girisler():
    with pytest.raises(ValueError):
        InputQuantity("x", 1.0, 0.1, distribution="poisson")
    with pytest.raises(ValueError):
        InputQuantity("x", 1.0, -0.1)
    with pytest.raises(ValueError):
        InputQuantity("2x", 1.0, 0.1)


def test_dogrusal_model_birlesik_belirsizlik():
    qs = [InputQuantity("a", 1.0, 3.0), InputQuantity("b", 2.0, 4.0)]
    budget = UncertaintyBudget(lambda a, b: a - b, qs)
    assert budget.output_value == pytest.approx(-1.0)
    assert budget.sensitivities["a"] == pytest.approx(1.0)
    assert budget.sensitivities["b"] == pytest.approx(-1.0)
    assert budget.combined_uncertainty == pytest.approx(5.0)
    assert sum(r.percent for r in budget.rows()) == pytest.approx(100.0)


def test_dogrusal_olmayan_modelde_sayisal_duyarlilik():
    # R = V / I  ->  dR/dV = 1/I,  dR/dI = -V/I²
    V, I = 10.0, 0.1
    qs = [InputQuantity("V", V, 0.001), InputQuantity("I", I, 1e-5)]
    budget = UncertaintyBudget(lambda V, I: V / I, qs)
    assert budget.sensitivities["V"] == pytest.approx(1 / I, rel=1e-6)
    assert budget.sensitivities["I"] == pytest.approx(-V / I ** 2, rel=1e-6)


def test_elle_verilen_duyarlilik_kullanilir():
    qs = [InputQuantity("a", 1.0, 1.0, sensitivity=3.0)]
    budget = UncertaintyBudget(lambda a: a, qs)
    assert budget.combined_uncertainty == pytest.approx(3.0)


def test_welch_satterthwaite():
    # Tek A tipi bileşen varsa νeff, o bileşenin serbestlik derecesine eşittir
    qs = [InputQuantity("a", 0.0, 1.0, dof=9)]
    assert UncertaintyBudget(lambda a: a, qs).effective_dof == pytest.approx(9)
    # İki eşit bileşen (ν=4 ve ∞): νeff = (2u²)² / (u⁴/4) = 16
    qs = [InputQuantity("a", 0.0, 1.0, dof=4), InputQuantity("b", 0.0, 1.0)]
    assert UncertaintyBudget(lambda a, b: a + b, qs).effective_dof == pytest.approx(16)


def test_kapsam_faktoru():
    sonsuz = UncertaintyBudget(lambda a: a, [InputQuantity("a", 0.0, 1.0)])
    assert sonsuz.coverage_factor(0.9545) == pytest.approx(2.0, abs=1e-3)
    assert sonsuz.coverage_factor(0.95) == pytest.approx(1.96, abs=1e-3)
    dokuz = UncertaintyBudget(lambda a: a, [InputQuantity("a", 0.0, 1.0, dof=9)])
    assert dokuz.coverage_factor(0.95) == pytest.approx(2.262, abs=1e-3)


def test_tekrarlanan_sembol_hata_verir():
    with pytest.raises(ValueError):
        UncertaintyBudget(lambda a: a, [InputQuantity("a", 0, 1), InputQuantity("a", 0, 1)])


@pytest.mark.parametrize("y, U, unit, beklenen", [
    (49.3e-6, 27.2e-6, "V", "E = (49 ± 28) µV"),
    (0.0216, 0.0613, "°C", "E = (0.022 ± 0.062) °C"),
    (100.01234, 0.0231, "Ω", "E = (100.012 ± 0.024) Ω"),
])
def test_sonuc_yazimi(y, U, unit, beklenen):
    assert format_result("E", y, U, unit) == beklenen
