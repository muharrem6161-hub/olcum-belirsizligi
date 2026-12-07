"""Ölçüm cihazı bağlantısı.

Gerçek cihazlar genellikle SCPI komutlarıyla (ör. ``*IDN?``,
``MEAS:VOLT:DC?``) ve PyVISA kütüphanesiyle kontrol edilir. Bu modüldeki
``SimulatedMultimeter`` aynı ``query`` arayüzünü taklit eder; böylece kod
cihaz olmadan geliştirilip test edilebilir, laboratuvarda ise yalnızca
bağlantı adresi verilerek gerçek cihaza geçilebilir.
"""

from __future__ import annotations

import random
from typing import Protocol


class Instrument(Protocol):
    def query(self, command: str) -> str: ...


class SimulatedMultimeter:
    """SCPI komutlarına yanıt veren sanal dijital multimetre (DMM).

    Parametreler
    ------------
    true_value: Girişe uygulanan gerçek gerilim (V).
    offset:     Cihazın sistematik hatası (V). Kalibrasyonla bulunmak istenen değer.
    noise:      Okumalardaki rastgele gürültünün standart sapması (V).
    resolution: Gösterge çözünürlüğü (V).
    """

    IDN = "UME-STAJ,SIM-DMM-6.5,0001,1.0"

    def __init__(self, true_value: float = 10.0, offset: float = 50e-6,
                 noise: float = 8e-6, resolution: float = 1e-6,
                 seed: int | None = None) -> None:
        self.true_value = true_value
        self.offset = offset
        self.noise = noise
        self.resolution = resolution
        self._rng = random.Random(seed)
        self.function = "VOLT:DC"

    def write(self, command: str) -> None:
        cmd = command.strip().upper()
        if cmd == "*RST":
            self.function = "VOLT:DC"
        elif cmd.startswith("CONF:"):
            self.function = cmd[len("CONF:"):]
        else:
            raise ValueError(f"Bilinmeyen SCPI komutu: {command}")

    def query(self, command: str) -> str:
        cmd = command.strip().upper()
        if cmd == "*IDN?":
            return self.IDN
        if cmd in ("READ?", "MEAS:VOLT:DC?", "MEASURE:VOLTAGE:DC?"):
            raw = self.true_value + self.offset + self._rng.gauss(0, self.noise)
            shown = round(raw / self.resolution) * self.resolution
            return f"{shown:+.9E}"
        raise ValueError(f"Bilinmeyen SCPI komutu: {command}")

    def close(self) -> None:
        pass


def open_instrument(resource: str | None = None, **simulator_options) -> Instrument:
    """Cihaza bağlanır.

    ``resource`` verilmezse simüle cihaz döner. Örneğin
    ``open_instrument("GPIB0::22::INSTR")`` ile gerçek cihaza PyVISA üzerinden
    bağlanılır (``pip install pyvisa`` gerekir).
    """
    if resource is None:
        return SimulatedMultimeter(**simulator_options)
    try:
        import pyvisa
    except ImportError as exc:
        raise ImportError("Gerçek cihaz için PyVISA gerekli: pip install pyvisa") from exc
    return pyvisa.ResourceManager().open_resource(resource)


def take_readings(instrument: Instrument, n: int, command: str = "MEAS:VOLT:DC?") -> list[float]:
    """Cihazdan n adet okuma alır."""
    if n < 1:
        raise ValueError("Okuma sayısı en az 1 olmalıdır")
    return [float(instrument.query(command)) for _ in range(n)]
