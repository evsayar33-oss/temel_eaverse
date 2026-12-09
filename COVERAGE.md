# Veri eksikleri ve bağımsız ileri test kontrolü

Kaynak: her birleşik gözlem · katalog: 2126 yöntem/hücre

Son gözlem (UTC): 2026-12-09T01:55:26+00:00

| Ölçüm | Eşleşme |
|---|---:|
| Kayıtlı | 153,072 |
| Şu anda hesaplanabilir | 54,118 |
| Şu anda veri eksik | 98,954 |
| En az bir kez hesaplanabilir | 61,462 |
| İleri fiyat bekliyor | 56,836 |
| Gerçek fiyatla sonuçlanmış yöntem | 26,362 |
| Henüz fiyatlı sonucu olmayan | 126,710 |
| Yalnız fiyatlanamayan pencere | 0 |
| Toplam fiyatlı yöntem-pencere | 57,128 |

Sütunlar farklı boyutlardır; mevcut veri eksikliği ve bekleyen/test edilmiş durumlar örtüşebilir.
SGOV kendi nakit referansına karşı kontrol olarak ölçülür; yatırım adayı değildir.
Eksik faktör nötr/başarısız sayılmaz; her gözlemde yeniden kontrol edilir.
Her yöntem ayrı ilerler, kendi bekleyen fiyat penceresi bitmeden yeni pencere açmaz.
Gerçekçi referans fiyat sonuçları 5/10/20/40 bp maliyet senaryosuyla ayrı gösterilir.
Bu hat keşif amaçlıdır. Bağımsız doğrulama, Paper veya LIVE onayı değildir.

| Varlık/vade | Kayıtlı | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı yöntem | Hiç fiyatlanmamış |
|---|---:|---:|---:|---:|---:|---:|
| SPY/4S | 2126 | 312 | 1814 | 312 | 568 | 1558 |
| SPY/1G | 2126 | 568 | 1558 | 568 | 568 | 1558 |
| SPY/1H | 2126 | 1088 | 1038 | 1088 | 1082 | 1044 |
| SPY/1A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| SPY/3A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| SPY/1Y | 2126 | 1082 | 1044 | 1082 | 0 | 2126 |
| QQQ/4S | 2126 | 174 | 1952 | 300 | 568 | 1558 |
| QQQ/1G | 2126 | 174 | 1952 | 304 | 568 | 1558 |
| QQQ/1H | 2126 | 174 | 1952 | 304 | 1074 | 1052 |
| QQQ/1A | 2126 | 174 | 1952 | 304 | 0 | 2126 |
| QQQ/3A | 2126 | 174 | 1952 | 174 | 0 | 2126 |
| QQQ/1Y | 2126 | 168 | 1958 | 168 | 0 | 2126 |
| DIA/4S | 2126 | 312 | 1814 | 312 | 312 | 1814 |
| DIA/1G | 2126 | 312 | 1814 | 312 | 312 | 1814 |
| DIA/1H | 2126 | 1088 | 1038 | 1088 | 1082 | 1044 |
| DIA/1A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| DIA/3A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| DIA/1Y | 2126 | 1082 | 1044 | 1082 | 0 | 2126 |
| IWM/4S | 2126 | 312 | 1814 | 312 | 312 | 1814 |
| IWM/1G | 2126 | 312 | 1814 | 312 | 312 | 1814 |
| IWM/1H | 2126 | 1088 | 1038 | 1088 | 1088 | 1038 |
| IWM/1A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| IWM/3A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| IWM/1Y | 2126 | 570 | 1556 | 570 | 0 | 2126 |
| SGOV/4S | 2126 | 186 | 1940 | 186 | 186 | 1940 |
| SGOV/1G | 2126 | 186 | 1940 | 186 | 186 | 1940 |
| SGOV/1H | 2126 | 576 | 1550 | 576 | 576 | 1550 |
| SGOV/1A | 2126 | 576 | 1550 | 576 | 0 | 2126 |
| SGOV/3A | 2126 | 576 | 1550 | 576 | 0 | 2126 |
| SGOV/1Y | 2126 | 566 | 1560 | 566 | 0 | 2126 |
| SHY/4S | 2126 | 312 | 1814 | 312 | 312 | 1814 |
| SHY/1G | 2126 | 312 | 1814 | 312 | 312 | 1814 |
| SHY/1H | 2126 | 1088 | 1038 | 1088 | 1088 | 1038 |
| SHY/1A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| SHY/3A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| SHY/1Y | 2126 | 1082 | 1044 | 1082 | 0 | 2126 |
| GLD/4S | 2126 | 312 | 1814 | 312 | 568 | 1558 |
| GLD/1G | 2126 | 312 | 1814 | 312 | 568 | 1558 |
| GLD/1H | 2126 | 1088 | 1038 | 1088 | 1088 | 1038 |
| GLD/1A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| GLD/3A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| GLD/1Y | 2126 | 1082 | 1044 | 1082 | 0 | 2126 |
| SLV/4S | 2126 | 568 | 1558 | 568 | 568 | 1558 |
| SLV/1G | 2126 | 568 | 1558 | 568 | 568 | 1558 |
| SLV/1H | 2126 | 1088 | 1038 | 1088 | 1088 | 1038 |
| SLV/1A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| SLV/3A | 2126 | 1088 | 1038 | 1088 | 0 | 2126 |
| SLV/1Y | 2126 | 1082 | 1044 | 1082 | 0 | 2126 |
| CPER/4S | 2126 | 110 | 2016 | 110 | 300 | 1826 |
| CPER/1G | 2126 | 110 | 2016 | 110 | 300 | 1826 |
| CPER/1H | 2126 | 174 | 1952 | 174 | 302 | 1824 |
| CPER/1A | 2126 | 174 | 1952 | 302 | 0 | 2126 |
| CPER/3A | 2126 | 174 | 1952 | 302 | 0 | 2126 |
| CPER/1Y | 2126 | 168 | 1958 | 296 | 0 | 2126 |
| USO/4S | 2126 | 174 | 1952 | 568 | 568 | 1558 |
| USO/1G | 2126 | 174 | 1952 | 568 | 310 | 1816 |
| USO/1H | 2126 | 1072 | 1054 | 2102 | 1072 | 1054 |
| USO/1A | 2126 | 302 | 1824 | 302 | 0 | 2126 |
| USO/3A | 2126 | 302 | 1824 | 302 | 0 | 2126 |
| USO/1Y | 2126 | 296 | 1830 | 296 | 0 | 2126 |
| IBIT/4S | 2126 | 570 | 1556 | 570 | 1082 | 1044 |
| IBIT/1G | 2126 | 570 | 1556 | 570 | 1082 | 1044 |
| IBIT/1H | 2126 | 2114 | 12 | 2114 | 2114 | 12 |
| IBIT/1A | 2126 | 2114 | 12 | 2114 | 0 | 2126 |
| IBIT/3A | 2126 | 2114 | 12 | 2114 | 0 | 2126 |
| IBIT/1Y | 2126 | 1074 | 1052 | 1074 | 0 | 2126 |
| ETHA/4S | 2126 | 570 | 1556 | 570 | 1082 | 1044 |
| ETHA/1G | 2126 | 570 | 1556 | 570 | 1082 | 1044 |
| ETHA/1H | 2126 | 2114 | 12 | 2114 | 2114 | 12 |
| ETHA/1A | 2126 | 2114 | 12 | 2114 | 0 | 2126 |
| ETHA/3A | 2126 | 2110 | 16 | 2110 | 0 | 2126 |
| ETHA/1Y | 2126 | 1074 | 1052 | 1074 | 0 | 2126 |

## Ayrıntı

- [Yöntem listesi, durum grupları ve eksik faktör kodları](state/coverage_forward/report.json)
- [Değiştirilmeyen gerçek karar ve sonuç kayıtları](state/coverage_forward/events)
- [Ana durum merkezi](STATUS.md)
- [Gözlem çalışmaları ve hatalar](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml)

Streamlit'te 'Eksik veri ve bağımsız ileri test' alanında varlık/vade seçerek her yöntemin durumunu, eksik faktörünü ve maliyet sonrası getirilerini gör.
