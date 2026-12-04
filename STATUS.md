# Capital Fusion — Durum merkezi

**Son kayıtlı gözlem (UTC):** 2026-12-04T23:19:44.318999+00:00  
**Sürüm:** CAPITAL_FUSION_V1 · **Tür:** İlk görülen gerçek kaynaklarla araştırma

> Bu rapor her başarılı gözlemde otomatik yenilenir. Eski tarih görünüyorsa [gözlem iş akışına](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml) bak. Paper/LIVE işlem onayı değildir.

## 1. Özet

**[Eksik veri ve yöntem bazlı bağımsız ileri test → COVERAGE.md](COVERAGE.md)**

| Ölçüm | Durum |
|---|---:|
| Varlık × vade hücresi | 72 |
| Kayıtlı sonlu araştırma yöntemi | 2.126 |
| Bu gözlemde hesaplanabilir yöntem-hücre eşleşmesi | 51.358 / 153.072 (%33,6) |
| Bu gözlemde hesaplanamayan eşleşme | 101.714 |
| Geçmiş arşiv kararları | 352 |
| Fiyatla eşleşen geçmiş pencere (örtüşme dahil) | 308 |
| Örtüşmeyen fiyatlı geçmiş pencere | 132 |
| Ölçülen geçmiş yöntem-varlık-vade sonucu | 10.070 |
| Kayıtlı ileri karar | 176 |
| Sonuç kaydı oluşan ileri pencere (fiyatlanamayan dahil) | 110 |
| Raporlanan son araştırma kohortlarında fiyatlı ileri pencere | 66 |
| Bağımsız inceleme bekleyen aktif çalışma | 0 |

**Hesaplanabilir eşleşme bir backtest sonucu değildir.** Hesaplanamayan eşleşmelerde bir veya daha fazla faktör yoktur, eskidir ya da varlığa/vadeye uygulanamaz. Bu bir yazılım hatası anlamına gelmez. Geçmiş arşiv keşfi de ileri test değildir. Yıllık vade dahil olmak üzere gelecek dönemler henüz sonuçlanmamış olabilir.

## 2. Vade bazında araştırma

| Vade | Hesaplanabilir / kayıtlı eşleşme | Geçmiş fiyatlı pencere (örtüşmeyen) | Geçmiş yöntem sonucu | İleri çalışma | İleri fiyatlı pencere |
|---|---:|---:|---:|---:|---:|
| 4 saat | 4.612 / 25.512 | 77 | 4.702 | 11 | 44 |
| 1 gün | 4.612 / 25.512 | 44 | 4.158 | 11 | 22 |
| 1 hafta | 11.776 / 25.512 | 11 | 1.210 | 11 | 0 |
| 1 ay | 11.006 / 25.512 | 0 | 0 | 11 | 0 |
| 3 ay | 11.002 / 25.512 | 0 | 0 | 11 | 0 |
| 1 yıl | 8.350 / 25.512 | 0 | 0 | 11 | 0 |

## 3. Veri eksikleri ve hatalar

- **Kayıtlı kaynak kalite kontrolü:** PASS.
- **Bağımsız kaynak karşılaştırması:** PARTIAL.
- **Gerçek iş akışı hataları:** [Gözlem geçmişi](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml) · [Sağlık denetimi](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/health.yml) · [CI](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/ci.yml) · [Radar çalışmaları](https://github.com/evsayar33-oss/global_capital_radar/actions). Kırmızı çalışma iş akışı başarısızlığıdır (kod, kaynak erişimi veya zamanlama); bu rapor yalnızca son kayıtlı durumu gösterir.

**Açık veri/teyit uyarıları:**
- aynı tarihli bağımsız akış karşılaştırması yok

| Analiz ailesi | Faktör bulunan hücre | Faktör bulunmayan hücre |
|---|---:|---:|
| Sermaye akışı | 42 | 30 |
| İstatistik | 51 | 21 |
| Likidite | 72 | 0 |
| Makro | 72 | 0 |
| Pozisyon | 52 | 20 |
| Rotasyon | 48 | 24 |
| Teknik | 58 | 14 |
| Yerel piyasa | 24 | 48 |
| Rejim | 72 | 0 |

### Kaynak saatleri (UTC)

| Kaynak | Alınan kaydın zamanı |
|---|---|
| adaptive | 2026-12-04T21:29:17.894066+00:00 |
| macro | 2026-12-04T11:37:05.569940+00:00 |
| native | 2026-12-04T21:29:17.894066+00:00 |
| rotation | 2026-12-04T21:29:00.656464+00:00 |

## 4. İleri test ve aday durumu

- **İleri sonuç bekliyor:** 66

| Varlık / vade | Durum | Karar | Fiyatlı pencere | Aday | İleri holdout |
|---|---|---:|---:|---|---:|
| CPER/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| CPER/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| CPER/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| DIA/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| DIA/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| DIA/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| ETHA/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| ETHA/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| ETHA/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| GLD/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| GLD/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| GLD/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| IBIT/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| IBIT/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IBIT/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| IWM/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| IWM/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| IWM/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| QQQ/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| QQQ/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| QQQ/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| SHY/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| SHY/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SHY/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| SLV/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| SLV/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SLV/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| SPY/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| SPY/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| SPY/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |
| USO/1A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/1G | İleri sonuç bekliyor | 4 | 2 | — | 0 |
| USO/1H | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/1Y | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/3A | İleri sonuç bekliyor | 1 | 0 | — | 0 |
| USO/4S | İleri sonuç bekliyor | 8 | 4 | — | 0 |

## 5. Ayrıntılı sonuç dosyaları

- [Son analiz ve ileri test ayrıntıları](state/latest.json)
- [Geçmiş araştırma: yöntem kimliği, örnek sayısı, maliyet sonrası SGOV farkı](state/fusion_replay.json)
- [Yeni ileri testin dondurulmuş kararları](state/fusion_decisions.jsonl)
- [Araştırma kuralları ve çalışma yöntemi](README.md)
- [Global Capital Radar makro raporu](https://github.com/evsayar33-oss/global_capital_radar/blob/main/LATEST.md)
- [Global Capital Radar rotasyon raporu](https://github.com/evsayar33-oss/global_capital_radar/blob/main/ROTATION.md)

- [Gerçek ileri sonuç kayıtları](state/fusion_outcomes.jsonl)
Yeni ileri sonuç ve kilitli test dosyaları yalnız gerçek sonuç oluştuğunda üretilir. Sonsuz olası formüllerin tamamı değil, kodda kayıtlı sonlu katalog araştırılır. SGOV nakit kontrolüdür; kendisine karşı ileri yatırım adayı sayılmaz.
