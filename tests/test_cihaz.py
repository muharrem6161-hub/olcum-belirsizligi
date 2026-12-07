import statistics

import pytest

from belirsizlik import SimulatedMultimeter, open_instrument, take_readings


def test_kimlik_sorgusu():
    assert open_instrument().query("*IDN?") == SimulatedMultimeter.IDN


def test_okumalar_beklenen_aralikta():
    dmm = SimulatedMultimeter(true_value=10.0, offset=50e-6, noise=5e-6, seed=0)
    readings = take_readings(dmm, 200)
    assert statistics.fmean(readings) == pytest.approx(10.00005, abs=2e-6)
    assert statistics.stdev(readings) == pytest.approx(5e-6, rel=0.2)


def test_okumalar_cozunurluge_yuvarlanir():
    dmm = SimulatedMultimeter(resolution=1e-3, seed=0)
    for r in take_readings(dmm, 20):
        assert round(r / 1e-3) * 1e-3 == pytest.approx(r, abs=1e-12)


def test_bilinmeyen_komut_hata_verir():
    with pytest.raises(ValueError):
        SimulatedMultimeter().query("FOO?")


def test_kucuk_harf_komut_kabul_edilir():
    float(SimulatedMultimeter(seed=1).query("meas:volt:dc?"))
