# Veri eksikleri ve bağımsız ileri test kontrolü

Kaynak: her birleşik gözlem · katalog: 2126 yöntem/hücre

Son gözlem (UTC): 2026-12-15T08:25:06+00:00

| Ölçüm | Eşleşme |
|---|---:|
| Kayıtlı | 153,072 |
| Şu anda hesaplanabilir | 47,318 |
| Şu anda veri eksik | 105,754 |
| En az bir kez hesaplanabilir | 61,514 |
| İleri fiyat bekliyor | 57,078 |
| Gerçek fiyatla sonuçlanmış yöntem | 27,662 |
| Henüz fiyatlı sonucu olmayan | 125,410 |
| Yalnız fiyatlanamayan pencere | 0 |
| Toplam fiyatlı yöntem-pencere | 89,078 |

Sütunlar farklı boyutlardır; mevcut veri eksikliği ve bekleyen/test edilmiş durumlar örtüşebilir.
SGOV kendi nakit referansına karşı kontrol olarak ölçülür; yatırım adayı değildir.
Eksik faktör nötr/başarısız sayılmaz; her gözlemde yeniden kontrol edilir.
Her yöntem ayrı ilerler, kendi bekleyen fiyat penceresi bitmeden yeni pencere açmaz.
Gerçekçi referans fiyat sonuçları 5/10/20/40 bp maliyet senaryosuyla ayrı gösterilir.
Bu hat keşif amaçlıdır. Bağımsız doğrulama, Paper veya LIVE onayı değildir.

| Varlık/vade | Kayıtlı | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı yöntem | Hiç fiyatlanmamış |
|---|---:|---:|---:|---:|---:|---:|
| SPY/4S | 2126 | 300 | 1826 | 306 | 568 | 1558 |
| SPY/1G | 2126 | 300 | 1826 | 306 | 568 | 1558 |
| SPY/1H | 2126 | 1074 | 1052 | 1088 | 1088 | 1038 |
| SPY/1A | 2126 | 1074 | 1052 | 1088 | 0 | 2126 |
| SPY/3A | 2126 | 1074 | 1052 | 1088 | 0 | 2126 |
| SPY/1Y | 2126 | 1072 | 1054 | 1086 | 0 | 2126 |
| QQQ/4S | 2126 | 170 | 1956 | 176 | 568 | 1558 |
| QQQ/1G | 2126 | 170 | 1956 | 176 | 568 | 1558 |
| QQQ/1H | 2126 | 1066 | 1060 | 1078 | 1074 | 1052 |
| QQQ/1A | 2126 | 292 | 1834 | 304 | 0 | 2126 |
| QQQ/3A | 2126 | 162 | 1964 | 174 | 0 | 2126 |
| QQQ/1Y | 2126 | 160 | 1966 | 172 | 0 | 2126 |
| DIA/4S | 2126 | 300 | 1826 | 306 | 312 | 1814 |
| DIA/1G | 2126 | 300 | 1826 | 306 | 312 | 1814 |
| DIA/1H | 2126 | 1074 | 1052 | 1088 | 1088 | 1038 |
| DIA/1A | 2126 | 1074 | 1052 | 1088 | 0 | 2126 |
| DIA/3A | 2126 | 1074 | 1052 | 1088 | 0 | 2126 |
| DIA/1Y | 2126 | 1072 | 1054 | 1086 | 0 | 2126 |
| IWM/4S | 2126 | 300 | 1826 | 306 | 312 | 1814 |
| IWM/1G | 2126 | 300 | 1826 | 306 | 312 | 1814 |
| IWM/1H | 2126 | 1076 | 1050 | 1088 | 1088 | 1038 |
| IWM/1A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| IWM/3A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| IWM/1Y | 2126 | 562 | 1564 | 574 | 0 | 2126 |
| SGOV/4S | 2126 | 174 | 1952 | 180 | 186 | 1940 |
| SGOV/1G | 2126 | 174 | 1952 | 180 | 186 | 1940 |
| SGOV/1H | 2126 | 564 | 1562 | 576 | 576 | 1550 |
| SGOV/1A | 2126 | 564 | 1562 | 576 | 0 | 2126 |
| SGOV/3A | 2126 | 564 | 1562 | 576 | 0 | 2126 |
| SGOV/1Y | 2126 | 558 | 1568 | 570 | 0 | 2126 |
| SHY/4S | 2126 | 300 | 1826 | 306 | 312 | 1814 |
| SHY/1G | 2126 | 300 | 1826 | 306 | 312 | 1814 |
| SHY/1H | 2126 | 1076 | 1050 | 1088 | 1088 | 1038 |
| SHY/1A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| SHY/3A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| SHY/1Y | 2126 | 1074 | 1052 | 1086 | 0 | 2126 |
| GLD/4S | 2126 | 300 | 1826 | 306 | 568 | 1558 |
| GLD/1G | 2126 | 300 | 1826 | 306 | 568 | 1558 |
| GLD/1H | 2126 | 1076 | 1050 | 1088 | 1088 | 1038 |
| GLD/1A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| GLD/3A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| GLD/1Y | 2126 | 1074 | 1052 | 1086 | 0 | 2126 |
| SLV/4S | 2126 | 300 | 1826 | 306 | 568 | 1558 |
| SLV/1G | 2126 | 300 | 1826 | 562 | 568 | 1558 |
| SLV/1H | 2126 | 1076 | 1050 | 1088 | 1088 | 1038 |
| SLV/1A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| SLV/3A | 2126 | 1076 | 1050 | 1088 | 0 | 2126 |
| SLV/1Y | 2126 | 1074 | 1052 | 1086 | 0 | 2126 |
| CPER/4S | 2126 | 160 | 1966 | 166 | 300 | 1826 |
| CPER/1G | 2126 | 160 | 1966 | 230 | 300 | 1826 |
| CPER/1H | 2126 | 162 | 1964 | 302 | 302 | 1824 |
| CPER/1A | 2126 | 162 | 1964 | 302 | 0 | 2126 |
| CPER/3A | 2126 | 162 | 1964 | 302 | 0 | 2126 |
| CPER/1Y | 2126 | 160 | 1966 | 300 | 0 | 2126 |
| USO/4S | 2126 | 556 | 1570 | 562 | 568 | 1558 |
| USO/1G | 2126 | 556 | 1570 | 562 | 568 | 1558 |
| USO/1H | 2126 | 2090 | 36 | 2102 | 2102 | 24 |
| USO/1A | 2126 | 290 | 1836 | 302 | 0 | 2126 |
| USO/3A | 2126 | 290 | 1836 | 302 | 0 | 2126 |
| USO/1Y | 2126 | 288 | 1838 | 300 | 0 | 2126 |
| IBIT/4S | 2126 | 302 | 1824 | 564 | 1082 | 1044 |
| IBIT/1G | 2126 | 302 | 1824 | 564 | 1082 | 1044 |
| IBIT/1H | 2126 | 1078 | 1048 | 2114 | 2114 | 12 |
| IBIT/1A | 2126 | 1078 | 1048 | 2114 | 0 | 2126 |
| IBIT/3A | 2126 | 1078 | 1048 | 2114 | 0 | 2126 |
| IBIT/1Y | 2126 | 554 | 1572 | 1078 | 0 | 2126 |
| ETHA/4S | 2126 | 302 | 1824 | 564 | 1082 | 1044 |
| ETHA/1G | 2126 | 302 | 1824 | 564 | 1082 | 1044 |
| ETHA/1H | 2126 | 1078 | 1048 | 2114 | 2114 | 12 |
| ETHA/1A | 2126 | 1078 | 1048 | 2114 | 0 | 2126 |
| ETHA/3A | 2126 | 1074 | 1052 | 2110 | 0 | 2126 |
| ETHA/1Y | 2126 | 554 | 1572 | 1078 | 0 | 2126 |

## Ayrıntı

- [Yöntem listesi, durum grupları ve eksik faktör kodları](state/coverage_forward/report.json)
- [Değiştirilmeyen gerçek karar ve sonuç kayıtları](state/coverage_forward/events)
- [Ana durum merkezi](STATUS.md)
- [Gözlem çalışmaları ve hatalar](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml)

Streamlit'te 'Eksik veri ve bağımsız ileri test' alanında varlık/vade seçerek her yöntemin durumunu, eksik faktörünü ve maliyet sonrası getirilerini gör.
