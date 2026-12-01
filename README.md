# Temel Eaverse — Birleşik sermaye araştırması

**[Tek durum merkezi: testler, kaynak eksikleri ve çalışma hataları → STATUS.md](STATUS.md)**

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
