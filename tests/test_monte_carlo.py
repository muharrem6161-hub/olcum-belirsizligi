import math

import numpy as np
import pytest

from belirsizlik import InputQuantity, UncertaintyBudget, run_monte_carlo, validate_gum
from belirsizlik.monte_carlo import sample_quantity


@pytest.mark.parametrize("factory", [
    lambda: InputQuantity("x", 5.0, 2.0),
    lambda: InputQuantity.rectangular("x", 5.0, 3.0),
    lambda: InputQuantity.triangular("x", 5.0, 3.0),
    lambda: InputQuantity.u_shaped("x", 5.0, 3.0),
])
def test_ornekleme_ortalama_ve_standart_sapmayi_korur(factory):
    q = factory()
    s = sample_quantity(q, 400_000, np.random.default_rng(0))
    assert s.mean() == pytest.approx(q.value, abs=0.01)
    assert s.std() == pytest.approx(q.standard_uncertainty, rel=0.01)


def test_dogrusal_normal_modelde_gum_ile_uyumlu():
    qs = [InputQuantity("a", 1.0, 0.3), InputQuantity("b", 2.0, 0.4)]
    model = lambda a, b: a + b
    budget = UncertaintyBudget(model, qs)
    mc = run_monte_carlo(model, qs, trials=2_000_000, seed=1)
    assert mc.mean == pytest.approx(3.0, abs=0.01)
    assert mc.std == pytest.approx(budget.combined_uncertainty, rel=0.01)
    assert validate_gum(budget, mc).passed


def test_baskin_dikdortgen_dagilimda_gum_dogrulamasi_basarisiz():
    qs = [InputQuantity.rectangular("a", 0.0, 1.0), InputQuantity("b", 0.0, 0.01)]
    model = lambda a, b: a + b
    budget = UncertaintyBudget(model, qs)
    mc = run_monte_carlo(model, qs, trials=200_000, seed=1)
    lo, hi = mc.interval
    # Gerçek %95,45 aralığı ±0,95 civarındadır, GUM ise ±2/√3 ≈ ±1,155 verir
    assert hi - lo < 2 * budget.expanded_uncertainty()
    assert not validate_gum(budget, mc).passed


def test_en_kisa_aralik_asimetrik_dagilimda_daha_dar():
    qs = [InputQuantity("x", 0.0, 1.0)]
    mc = run_monte_carlo(lambda x: np.exp(x), qs, trials=200_000, seed=2)
    lo_s, hi_s = mc.shortest_interval
    lo, hi = mc.interval
    assert hi_s - lo_s < hi - lo


def test_ayni_tohum_ayni_sonuc():
    qs = [InputQuantity("x", 0.0, 1.0)]
    a = run_monte_carlo(lambda x: x, qs, trials=5000, seed=7)
    b = run_monte_carlo(lambda x: x, qs, trials=5000, seed=7)
    assert np.array_equal(a.samples, b.samples)


def test_vektorlesmemis_model_hata_verir():
    qs = [InputQuantity("x", 0.0, 1.0)]
    with pytest.raises(ValueError):
        run_monte_carlo(lambda x: math.fsum([1.0]), qs, trials=5000)
