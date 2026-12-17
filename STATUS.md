# Capital Fusion — Durum merkezi

**Son kayıtlı gözlem (UTC):** 2026-12-17T00:38:25.753872+00:00  
**Sürüm:** CAPITAL_FUSION_V1 · **Tür:** İlk görülen gerçek kaynaklarla araştırma

> Bu rapor her başarılı gözlemde otomatik yenilenir. Eski tarih görünüyorsa [gözlem iş akışına](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml) bak. Paper/LIVE işlem onayı değildir.

## 1. Özet

**[Eksik veri ve yöntem bazlı bağımsız ileri test → COVERAGE.md](COVERAGE.md)**

| Ölçüm | Durum |
|---|---:|
| Varlık × vade hücresi | 72 |
| Kayıtlı sonlu araştırma yöntemi | 2.126 |
| Bu gözlemde hesaplanabilir yöntem-hücre eşleşmesi | 49.924 / 153.072 (%32,6) |
| Bu gözlemde hesaplanamayan eşleşme | 103.148 |
| Geçmiş arşiv kararları | 759 |
| Fiyatla eşleşen geçmiş pencere (örtüşme dahil) | 726 |
| Örtüşmeyen fiyatlı geçmiş pencere | 264 |
| Ölçülen geçmiş yöntem-varlık-vade sonucu | 24.714 |
| Kayıtlı ileri karar | 836 |
| Sonuç kaydı oluşan ileri pencere (fiyatlanamayan dahil) | 737 |
| Raporlanan son araştırma kohortlarında fiyatlı ileri pencere | 209 |
| Bağımsız inceleme bekleyen aktif çalışma | 0 |

**Hesaplanabilir eşleşme bir backtest sonucu değildir.** Hesaplanamayan eşleşmelerde bir veya daha fazla faktör yoktur, eskidir ya da varlığa/vadeye uygulanamaz. Bu bir yazılım hatası anlamına gelmez. Geçmiş arşiv keşfi de ileri test değildir. Yıllık vade dahil olmak üzere gelecek dönemler henüz sonuçlanmamış olabilir.

## 2. Vade bazında araştırma

| Vade | Hesaplanabilir / kayıtlı eşleşme | Geçmiş fiyatlı pencere (örtüşmeyen) | Geçmiş yöntem sonucu | İleri çalışma | İleri fiyatlı pencere |
|---|---:|---:|---:|---:|---:|
| 4 saat | 2.174 / 25.512 | 154 | 5.984 | 11 | 132 |
| 1 gün | 2.174 / 25.512 | 88 | 5.206 | 11 | 66 |
| 1 hafta | 12.626 / 25.512 | 22 | 13.524 | 11 | 11 |
| 1 ay | 11.854 / 25.512 | 0 | 0 | 11 | 0 |
| 3 ay | 11.850 / 25.512 | 0 | 0 | 11 | 0 |
| 1 yıl | 9.246 / 25.512 | 0 | 0 | 11 | 0 |

## 3. Veri eksikleri ve hatalar

- **Kayıtlı kaynak kalite kontrolü:** DEGRADED.
- **Bağımsız kaynak karşılaştırması:** PARTIAL.
- **Gerçek iş akışı hataları:** [Gözlem geçmişi](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml) · [Sağlık denetimi](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/health.yml) · [CI](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/ci.yml) · [Radar çalışmaları](https://github.com/evsayar33-oss/global_capital_radar/actions). Kırmızı çalışma iş akışı başarısızlığıdır (kod, kaynak erişimi veya zamanlama); bu rapor yalnızca son kayıtlı durumu gösterir.
- **Güncel birincil akış:** 0 / 12 fon.
- **Doğrulanmış akış vadeleri:** 45 / 60; alternatif gözlemler dahil, 4 saatlik akış iddiası yok.

**Açık veri/teyit uyarıları:**
- radar: birincil akış doğrulanamadı: SPY, QQQ, DIA, IWM, SGOV, SHY, GLD, SLV, CPER, USO, IBIT, ETHA
- radar: vade bazlı güncel veri eksik: QQQ/1G, QQQ/1H, QQQ/1A, QQQ/3A, QQQ/1Y, CPER/1G, CPER/1H, CPER/1A, CPER/3A, CPER/1Y, USO/1G, USO/1H, USO/1A, USO/3A, USO/1Y
- tier1: güncel varlık/vade yön kaydı eksik: SPY/4S, SPY/1G, QQQ/4S, QQQ/1G, GLD/4S, GLD/1G, SLV/4S, SLV/1G, IBIT/4S, IBIT/1G, ETHA/4S, ETHA/1G
- aynı tarihli bağımsız akış karşılaştırması yok

| Analiz ailesi | Faktör bulunan hücre | Faktör bulunmayan hücre |
|---|---:|---:|
| Sermaye akışı | 54 | 18 |
| İstatistik | 56 | 16 |
| Likidite | 72 | 0 |
| Makro | 72 | 0 |
| Pozisyon | 31 | 41 |
| Rotasyon | 48 | 24 |
| Teknik | 48 | 24 |
| Yerel piyasa | 12 | 60 |
| Rejim | 72 | 0 |

### Kaynak saatleri (UTC)

| Kaynak | Alınan kaydın zamanı |
|---|---|
| adaptive | 2026-12-16T21:42:45.274649+00:00 |
| macro | 2026-12-16T10:47:07.338806+00:00 |
| native | 2026-12-16T21:42:45.274649+00:00 |
| rotation | 2026-12-16T21:42:31.627783+00:00 |

## 4. İleri test ve aday durumu

- **İleri sonuç bekliyor:** 66

| Varlık / vade | Durum | Karar | Fiyatlı pencere | Aday | İleri holdout |
|---|---|---:|---:|---|---:|
| CPER/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| CPER/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| CPER/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| DIA/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| DIA/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| DIA/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| ETHA/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| ETHA/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| ETHA/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| GLD/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| GLD/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| GLD/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| IBIT/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| IBIT/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| IBIT/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| IWM/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| IWM/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| IWM/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| QQQ/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| QQQ/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| QQQ/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| SHY/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| SHY/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| SHY/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| SLV/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| SLV/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| SLV/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| SPY/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| SPY/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| SPY/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |
| USO/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/1G | İleri sonuç bekliyor | 17 | 6 | — | 0 |
| USO/1H | İleri sonuç bekliyor | 3 | 1 | — | 0 |
| USO/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/4S | İleri sonuç bekliyor | 53 | 12 | — | 0 |

## 5. Ayrıntılı sonuç dosyaları

- [Son analiz ve ileri test ayrıntıları](state/latest.json)
- [Geçmiş araştırma: yöntem kimliği, örnek sayısı, maliyet sonrası SGOV farkı](state/fusion_replay.json)
- [Yeni ileri testin dondurulmuş kararları](state/fusion_decisions.jsonl)
- [Araştırma kuralları ve çalışma yöntemi](README.md)
- [Global Capital Radar makro raporu](https://github.com/evsayar33-oss/global_capital_radar/blob/main/LATEST.md)
- [Global Capital Radar rotasyon raporu](https://github.com/evsayar33-oss/global_capital_radar/blob/main/ROTATION.md)

- [Gerçek ileri sonuç kayıtları](state/fusion_outcomes.jsonl)
Yeni ileri sonuç ve kilitli test dosyaları yalnız gerçek sonuç oluştuğunda üretilir. Sonsuz olası formüllerin tamamı değil, kodda kayıtlı sonlu katalog araştırılır. SGOV nakit kontrolüdür; kendisine karşı ileri yatırım adayı sayılmaz.
