# Ölçüm Belirsizliği Hesaplayıcı

![Testler](https://github.com/muharrem6161-hub/olcum-belirsizligi/actions/workflows/testler.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Lisans](https://img.shields.io/badge/lisans-MIT-green)

Kalibrasyon ve ölçüm sonuçları için **GUM (JCGM 100:2008)** yöntemiyle belirsizlik bütçesi oluşturan, sonucu **Monte Carlo (JCGM 101:2008, GUM Ek 1)** yöntemiyle doğrulayan bir Python kütüphanesi. Ölçüm cihazından okuma almak için SCPI/PyVISA uyumlu bir arayüz de içerir.

![GUM ve Monte Carlo karşılaştırması](docs/termometre_kalibrasyonu.png)

*Çözünürlüğün baskın olduğu bir termometre kalibrasyonu. GUM çıktıyı normal dağılımlı varsayar (mor), gerçek dağılım ise basıktır (yeşil). Bu yüzden GUM aralığı gereğinden geniş çıkar. Kütüphane bu durumu otomatik olarak tespit eder.*

## Neden?

Kalibrasyon laboratuvarlarında belirsizlik bütçeleri çoğunlukla Excel'de elle hazırlanır. Bu yöntem hataya açıktır, sürüm takibi zordur ve doğrusal olmayan modellerde ya da normal olmayan dağılımlarda GUM'un varsayımları sessizce bozulabilir. Bu proje şunları amaçlar:

- Bütçeyi **kod olarak** tanımlamak: tekrarlanabilir, test edilebilir, Git ile izlenebilir (ISO/IEC 17025, madde 7.11)
- GUM sonucunu **Monte Carlo ile otomatik doğrulamak**
- Ölçüm alma, hesaplama ve raporlamayı **tek bir akışta** birleştirmek

## Özellikler

| Özellik | Açıklama |
|---|---|
| A tipi değerlendirme | Tekrarlı okumalardan ortalama, `s/√n` ve serbestlik derecesi |
| B tipi değerlendirme | Sertifika (U/k), dikdörtgen, üçgen, U-biçimli dağılım, çözünürlük |
| Duyarlılık katsayıları | Elle verilebilir ya da model fonksiyonundan **sayısal türevle** otomatik hesaplanır |
| Welch-Satterthwaite | Etkin serbestlik derecesi ve t dağılımından kapsam faktörü `k` |
| Monte Carlo | 10⁶ denemeyle yayılım, simetrik ve en kısa kapsam aralığı |
| GUM doğrulaması | JCGM 101 Bölüm 8'deki sayısal tolerans kriteri |
| Cihaz arayüzü | SCPI komutlarına yanıt veren simüle multimetre, gerçek cihaz için PyVISA |
| Raporlama | Konsol tablosu, Markdown raporu, karşılaştırma grafiği |

## Kurulum

```bash
git clone https://github.com/KULLANICI_ADIN/olcum-belirsizligi.git
cd olcum-belirsizligi
pip install -r requirements.txt
```

Gerçek bir cihaza bağlanmak için ayrıca: `pip install pyvisa`

## Hızlı başlangıç

Bir direncin gerilim ve akım ölçümünden hesaplanması (`R = V / I`, doğrusal olmayan model):

```python
from belirsizlik import InputQuantity, UncertaintyBudget, run_monte_carlo

def model(V, I):
    return V / I

girisler = [
    InputQuantity.from_certificate("V", 10.0012, 0.0004, k=2, description="Gerilim", unit="V"),
    InputQuantity.from_certificate("I", 0.100003, 0.000004, k=2, description="Akım", unit="A"),
]

butce = UncertaintyBudget(model, girisler, output_symbol="R", output_unit="Ω")
print(butce.to_text())

mc = run_monte_carlo(model, girisler, seed=1)
print(mc.interval)
```

Çıktı:

```
Sembol  Açıklama  Tip  Dağılım  Değer       u(xi)   ci     ui(y)  νi  Katkı %
------  --------  ---  -------  ----------  ------  -----  -----  --  -------
V       Gerilim   B    Normal   10.0012 V   200 µV  10     2 mΩ   ∞   50.0
I       Akım      B    Normal   0.100003 A  2 µA    -1000  2 mΩ   ∞   50.0
------  --------  ---  -------  ----------  ------  -----  -----  --  -------
Birleşik standart belirsizlik uc = 2.83 mΩ
Etkin serbestlik derecesi νeff = ∞
Kapsam faktörü k = 2.000 (p ≈ 95.45 %)
Genişletilmiş belirsizlik U = 5.66 mΩ
Sonuç: R = (100.0090 ± 0.0057) Ω
```

Duyarlılık katsayıları (`ci = 1/I = 10` ve `ci = -V/I² ≈ -1000`) elle yazılmadı, modelden otomatik hesaplandı.

## Örnekler

### 1. Dijital multimetre kalibrasyonu (10 V DC)

```bash
python ornekler/dmm_kalibrasyonu.py
```

Simüle multimetreden SCPI komutlarıyla 10 okuma alır, beş bileşenli bütçeyi kurar, Monte Carlo ile doğrular ve `ciktilar/` klasörüne Markdown raporu ile grafik kaydeder. Laboratuvarda gerçek cihazla çalıştırmak için yalnızca adres vermek yeterlidir:

```bash
python ornekler/dmm_kalibrasyonu.py --cihaz "GPIB0::22::INSTR"
```

![DMM kalibrasyonu](docs/dmm_kalibrasyonu.png)

Bu örnekte bileşenler normal ve dikdörtgen dağılımların dengeli bir karışımıdır, bu yüzden GUM sonucu Monte Carlo doğrulamasından **geçer**.

### 2. Termometre kalibrasyonu: GUM'un yetersiz kaldığı durum

```bash
python ornekler/termometre_kalibrasyonu.py
```

0,1 °C çözünürlüklü bir termometrede çözünürlük katkısı toplam varyansın yaklaşık %89'unu oluşturur. GUM k = 2 ile ±0,061 °C verirken Monte Carlo'nun bulduğu gerçek aralık yaklaşık ±0,055 °C'dir. Doğrulama **başarısız olur** ve Monte Carlo sonucunun raporlanması gerektiği belirtilir.

## Proje yapısı

```
olcum-belirsizligi/
├── belirsizlik/
│   ├── gum.py            # Giriş büyüklükleri, GUM bütçesi, sonuç yazımı
│   ├── monte_carlo.py    # Örnekleme, Monte Carlo yayılımı, GUM doğrulaması
│   ├── cihaz.py          # Simüle multimetre ve PyVISA bağlantısı
│   └── rapor.py          # Grafik ve Markdown raporu
├── ornekler/             # Çalıştırılabilir kalibrasyon senaryoları
├── tests/                # pytest testleri
├── docs/                 # README görselleri
└── .github/workflows/    # Her push'ta testleri çalıştıran CI
```

## Testler

```bash
pip install pytest
pytest -v
```

Testler; dağılım bölenlerini, A tipi değerlendirmeyi, Welch-Satterthwaite formülünü, t dağılımından kapsam faktörünü, sayısal duyarlılık katsayılarını, Monte Carlo örneklemesinin doğruluğunu ve GUM doğrulama kriterinin hem geçen hem de başarısız olan durumlarını kontrol eder. GitHub Actions her `push` işleminde testleri Python 3.10, 3.11 ve 3.12 ile çalıştırır.

## Yöntem hakkında kısa not

**GUM yöntemi:** Model birinci dereceden Taylor açılımıyla doğrusallaştırılır:

```
uc²(y) = Σ (ci · u(xi))²        ci = ∂f/∂xi
νeff   = uc⁴ / Σ (ci · u(xi))⁴ / νi
U      = k · uc,   k = t_p(νeff)
```

**Monte Carlo yöntemi:** Her giriş kendi olasılık dağılımından (A tipi için ölçeklenmiş t, B tipi için normal/dikdörtgen/üçgen/arksinüs) örneklenir, model her örnek için çalıştırılır ve çıktı dağılımının kuantillerinden kapsam aralığı bulunur. Doğrulama için `uc` iki anlamlı basamakla `c × 10^l` biçiminde yazılır, tolerans `δ = ½ × 10^l` olarak alınır. GUM aralığının iki ucu da Monte Carlo aralığına `δ` mesafesinden yakınsa GUM sonucu geçerli kabul edilir.

## Yol haritası

- [ ] Dijital Kalibrasyon Sertifikası (DCC, XML) çıktısı
- [ ] Korelasyonlu giriş büyüklükleri (kovaryans matrisi)
- [ ] Çok çıktılı modeller (JCGM 102)
- [ ] Bütçeyi web arayüzünden düzenleme (Streamlit)

## Kaynaklar

- JCGM 100:2008, *Evaluation of measurement data: Guide to the expression of uncertainty in measurement (GUM)*
- JCGM 101:2008, *Supplement 1: Propagation of distributions using a Monte Carlo method*
- JCGM 200:2012, *International vocabulary of metrology (VIM)*
- EA-4/02 M:2022, *Evaluation of the Uncertainty of Measurement in Calibration*

## Lisans

MIT
