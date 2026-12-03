# Temel Eaverse — Birleşik sermaye araştırması

**[Tek durum merkezi: testler, kaynak eksikleri ve çalışma hataları → STATUS.md](STATUS.md)**

## Kontrol alanı

| Neyi kontrol edeceğim? | Doğrudan bağlantı |
|---|---|
| Genel sonuç, kaynak eksikleri, araştırma ve bağımsız doğrulama | [STATUS.md](STATUS.md) |
| Veri eksik olan tüm yöntemler ve kombinasyonlar; ayrı ileri test kapsamı | [COVERAGE.md](COVERAGE.md) |
| Geçmiş arşiv testi (yalnızca keşif) | [fusion_replay.json](state/fusion_replay.json) |
| Kilitli ileri test kararları | [fusion_decisions.jsonl](state/fusion_decisions.jsonl) |
| En son veri ve sonuçlar | [latest.json](state/latest.json) |
| Gözlem hataları ve manuel çalıştırma | [Actions → Birleşik gözlem](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml) |
| CI doğrulaması | [Actions → CI](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/ci.yml) |
| Radar kaynak/rotasyon araştırması | [Makro](https://github.com/evsayar33-oss/global_capital_radar/blob/main/LATEST.md) · [Rotasyon](https://github.com/evsayar33-oss/global_capital_radar/blob/main/ROTATION.md) · [Native](https://github.com/evsayar33-oss/global_capital_radar/blob/main/NATIVE_RESEARCH.md) · [Bağımsız strateji araştırması](https://github.com/evsayar33-oss/global_capital_radar/actions/workflows/native_strategy_research.yml) |

### Eksik veri nedeniyle hiçbir kayıtlı yöntem unutulmaz

- Katalog: **2.126 yöntem × 72 varlık/vade hücresi = 153.072 eşleşme**.
  9 ailenin 511 boş olmayan altkümesi, AND/çoğunluk ve ters yönleri,
  49 ölçümün tekil/ters hipotezleri ve iki kontrol dahil.
- Her 4 saatlik gerçek gözlemde tüm katalog tekrar kontrol edilir; eksik
  her kombinasyonun hangi faktörü beklediği kayıtlıdır.
- Veri geldiğinde ilgili yöntem, diğer yöntemlerin vadesini beklemeden
  kendi bağımsız ileri penceresine girer. Bir yöntem için eşzamanlı
  örtüşen pencere açılmaz; sonuçlanır veya fiyatlanamazsa yeniden izlenir.
- Hesaplanamayan veri uydurulmaz; uygulanamaz kaynak/varlık eşleşmeleri
  de eksik olarak görünür. Hiçbir hesaplanamaz yöntem sıfır getiri, başarısız
  yöntem veya onaylanmış strateji sayılmaz.
- Gerçek fiyat referansı ile her yöntem için 5/10/20/40 bp maliyet sonrası
  SGOV farkı ayrı ölçülür. SGOV kendi nakit referansına karşı kontrol
  olarak izlenir. Bu ayrı hat seçim/terfi yapmaz; kilitli eğitim/holdout
  ve Superlab kapısı aynen korunur.
- 4 saat, 1 gün, 1 hafta, 1 ay, 3 ay ve 1 yıl vadeleri kendi gerçek
  fiyat penceresini bekler. Gerçek yıllık sonuç bir yıl dolmadan oluşmaz.
- Aylık parçalı, değiştirilmeyen karar/sonuç günlüğü ve bit maskeli
  yöntem grupları tekrar eden satırları azaltır. Katalog kimliği
  değişirse eski kanıtlar yeni araştırmayla karıştırılmaz.
- [COVERAGE.md](COVERAGE.md) her başarılı çalışmada otomatik güncellenir.
  Streamlit'te **Eksik veri ve bağımsız ileri test** bölümünde her
  varlık/vade için tüm yöntemler, eksik faktör ve sonuçlar bulunur.
  Sonsuz matematiksel formüller ve bütün olası sürekli parametre değerleri
  değil, tanımlı sonlu katalog izlenir.


Global Capital Radar ve Tier-1 ayrı kalır. Radar, salt okunur sürümlü kaynak
paketini sağlar; burada bütün varlık/vade analizi ve gölge yöntem araştırması
yapılır. 12 ETF × 6 vade (72 hücre), SGOV nakit karşılaştırma aracıdır.

## Veri ve yöntem
- Radar'ın rotasyon, makro, native ve adaptif araştırma arşivleri ayrı
  kaynak tarihleri, SHA-256 ve gerçek checkout commit SHA ile taşınır.
- Tier-1 4s/1g için **varlığa özgü güncel yön kaydıdır**. Genel başarı
  oranı ve giriş izni buraya kopyalanmaz. Endeks/spot → ETF eşlemesi
  yön hipotezidir, aynı işlem aracı değildir.
- 4 saatlik akış, son yayımlanan günlük verinin bağlamıdır; 4 saatlik
  gerçek fon akışı olarak gösterilmez.
- 9 aile: akış, istatistik, likidite, makro, COT, rotasyon, teknik,
  native (fonlama, stok/vade farkı bağlamı), rejim. Tüm boş olmayan
  aile altkümeleri, AND ve çoğunluk, ters yön hipotezleri ve tekil
  ölçüm varyantları her hücre için üretilir. Aynı kökenli akış ve
  istatistik oyları; rotasyon ve teknik oyları çoğunlukta gruplanır. Bunlar nedensellik kanıtı
  değildir; eksik veri ayrı UNAVAILABLE durumudur.
- Makro etkiler ve eşikler **önceden kayıtlı hipotezlerdir**; sonsuz
  reel parametrelerin tamamı veya her mümkün matematiksel formül
  denenmiş sayılmaz. Gecikmeli/aylık veriler kaynak vadesini korur.

## Kilitli, karşılaştırılabilir ileri araştırma
Her karar anında gerçek kaynaklar dondurulur. Eski 360 kayıt ve önceki
gözlemler arşiv olarak korunur, yeni yöntemlerin geçmiş başarısı sayılamaz.
Yöntemler ortak açık fiyatları ve SGOV ile 5/10/20/40 bp maliyet
varsayımlarında değerlendirilir. Bekle/azaltma nakitte kalma demektir,
short veya kaldıraç yoktur. Yahoo açılış fiyatları referans, icra fiyatı
değildir. 4s tam bitişi aynı seansın 4 ardışık saatlik aralığını gerektirir.
Diğer vadeler takvim günleri/ayları/yılları ve sonraki uygun ortak seansla
ölçülür; gecikme sınırı aşılırsa gözlem fiyatlanamaz. Fiyatlanamayan pencere
geçersiz veri olarak saklanır, kaybolmaz.

İlk 30 örtüşmeyen olgun karar eğitim kohortudur; kural bir kez kilitlenir,
yalnız kilitten **sonra** edinilen 25 ayrı pencere örneklem dışı sonuç
oluşturur. Aynı varlık, vade, zaman ve maliyette akış, makro, teknik, sürekli
varlık ve nakit kontrolüyle eşleşen fark ölçülür. Bekleme sonuçları
karşılaştırmaya dahil edilir. Gölge yöntem sonuçları kazananı değiştirmez.
Riskte sabit %20 drawdown kapısı yoktur; gerçek net sermaye yolu, gözlenen
sıfırlanma, açık toparlanma süresi, kontrolle göreli toparlanma ve blok
bootstrap stres senaryoları incelenir. Gelecekte sıfırlanma olmayacağı
garanti edilemez. Olasılık yalnız yeterli eğitim olayı varsa kalibrasyon
tanısıdır. Alt/üst güven aralıkları blok önyükleme tanısıdır.

Sabit SHA ile Quant Superlab'ın PBO/DSR ve ortak blok yeniden örnekleme
işlevleri çağrılır. PBO yalnız tam hizalı, açıkça raporlanan aday kohortu
içindir; DSR'de toplam kayıtlı deneme sayısı kullanılır. Eksik panelde
ölçüm uydurulmaz. Bu bağımsız matematiksel araştırma denetimidir; resmi
Superlab ACCEPT, Paper işlem onayı veya LIVE izni değildir.

## Çalıştırma
Actions her 4 saatte bir kaynakları ayrı checkout eder; kaynak repolara
yazmaz. `python run.py --radar-dir /path/to/radar --tier-dir /path/to/tier-audit --superlab-dir /path/to/superlab`
karar ve sonuçları kaydeder. Yerel deneme için `--offline` kullanın;
fixture hiçbir zaman ileri kanıt üretmez. `pip install -e '.[test]'; pytest`.
`streamlit run app.py` tüm varlık/vade matrisini ve ileri testleri gösterir.

Depolama: eski tam gözlem arşivi korunur fakat yeni motor her dört saatte
bir tüm JSON kaynaklarını tekrar eklemez. Yeni karar kaydı yalnız kompakt
faktörler, kaynak commit'leri, yöntem commit'i ve kanıt özeti içerir. Ham
kaynak Git SHA ile yeniden okunabilir. Son panel atomik yenilenir.
Tamamlanan kilitli testler saklanır; yeni eğitim kohortu önceki sonuçları
yeniden kullanmaz. Veri yetersiz ilk blok sonraki kohortları engellemez.

Ayrıca günlük arşiv keşfi son 45 gün / en fazla 120 tarihli rotasyon
anlık görüntüsünü, yalnız o tarihten önce kaydedilmiş diğer kaynaklarla
birleştirir. Her hesaplanabilir hipotezin aynı tarihli gerçek fiyat
referansıyla 20 bp sonrası sonucu ayrı `state/fusion_replay.json` dosyasına
yazılır. Araştırma önceden kayıtlı olmadığı için hiçbir geçmiş sonuç
ileriye dönük kanıt veya terfi olamaz. Yıllık vade için 45 günlük arşiv
sonuç vermiyorsa açıkça ölçülemez. Bu, uzun tarihli PIT backtest değildir.


### Otomatik repo koruması

Repository Guardian kapasite ve zamanlama denetimini `ops-health/repository-health.json` dosyasına yazar; geçmişi veya kanıtları silmez. State health, son geçerli gerçek gözlem 10 saati geçtiğinde ve son 4 saatte bir deneme ya da aktif iş yoksa yalnız normal Birleşik gözlem akışını tetikler. Tetik kabulü başarılı gözlem değildir; eksik veya bozuk kayıtlar başarılı sayılmaz.

### Teknik × temel ileri deneyleri

[Ayrı kapsama raporu](COVERAGE_CROSS.md) ilk üretim gözleminde oluşturulur. Teknik yön ve fiyat momentumu; tekil akış, z-skor, yüzdelik, AUM, likidite, makro ve pozisyon girdileriyle eşleştirilir. Uyum, karşıtlık ve ters kontroller ayrı dondurulur. Eksik girdi sıfır veya başarısız sayılmaz; sonraki gerçek gözlemde yeniden değerlendirilir. Bu ayrı kanıt defteri mevcut aile defterini değiştirmez ve PAPER veya LIVE izni vermez.


## Araştırma kapsamı — ortak Superlab kontrolü

- [Native research Actions](../../actions/workflows/native_strategy_research.yml): `research_scope.json` teknik, temel/olay, hesaplama, yön, işlem, sentez, bağımsız doğrulama ve kapasite boyutlarını ayırır. `IMPLEMENTATION_PRESENT_NOT_TEST_PROOF` gerçek test sonucu değildir.
- Yerel veri yalnız kendi repo iş akışında; tek gerçek kaynak, sınırlı iş paketleri, mevcut guardian arşivi. PAPER ve LIVE onayından bağımsız.
- Mevcut kapsam motorları kendi katalog ve ileri kanıt kapılarıyla çalışmaya devam eder.
