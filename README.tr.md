# Kağıttaki Orman, Uydudaki Orman (Türkçe özet)

Uydular ve açık veriler bir bölgenin ormanı, yangını, iklimi, suyu, arazisi ve nüfusu için ne gösteriyor? Resmi kayıt da aynısını mı söylüyor? Bu yazılım cevapları Avrupa Birliği ve Türkiye'nin NUTS-3 bölgeleri (Türkiye'de 81 il) için bir araya getirir. **Sistem CSV dosyalarıyla çalışır: bütün tablolar CSV'dir, veritabanı ve sunucu gerekmez.**

**Hangi CSV'de ne var?** [Veri sözlüğü](data/README.md) her dosyayı ve sütunu açıklar (İngilizce).

## İçinde ne var?

- **Harita:** Orman, yangın, hava, su, arazi örtüsü, nüfus, yeşil alan ve öncelik gruplarında 56 katman.
- **Endeksler:** Orman, yeşil, tarım, sıcak ve kuraklık, su sıkıntısı, yangın ve insan baskısı endeksleri hazır gelir. Katman ve ağırlık seçip kendi endeksini de kurabilirsin.
- **Kayıt ile uydu:** Resmi orman ve yangın kaydını uydunun gördüğüyle karşılaştırır. Resmi tabloyu sen indirip verirsin.
- **Yangın önceliği:** Altı ölçütü, yayımlanmış çalışmalardan çekilen 2.000 ağırlık takımıyla birleştirir. Karşılaştırma için TOPSIS de hesaplanır.
- **Yangın havası modeli:** Yaz havası kötüleşince yanan alanın ne kadar arttığını hesaplar.

## Kurmak ve çalıştırmak

Python 3.10 ya da üstü gerekir. Depo klasöründe:

```
pip install .
forest-on-paper run
```

Komut yaklaşık on saniye sürer. Tabloları `results/` klasörüne yazar ve her sayıyı `data/reference/` içindeki örnek çıktıyla karşılaştırır. Kurulum doğruysa 104 öncelikli bölge ve bütün satırlarda "same" görünür. Bu 104'e, kendi sonucu gizlenen Şırnak ile Hakkari de dahildir.

Harita için bölge sınırları bir kez Eurostat GISCO'dan indirilir:

```
forest-on-paper borders
```

Sonra `map/index.html` dosyası tarayıcıda açılır, internet gerekmez. Sınırlar depoda yok, çünkü kullanım koşulları dosyayı başkasına vermeyi kapsamıyor.

Kayıt ile uydu karşılaştırması için Orman Genel Müdürlüğü'nün [resmi istatistikler sayfasından](https://www.ogm.gov.tr/tr/e-kutuphane/resmi-istatistikler) 2019-2024 yıllarının "Ormancılık İstatistikleri" arşivleri indirilir, tek klasöre açılır ve şu komutlar çalıştırılır:

```
pip install ".[records]"
forest-on-paper records --ogm KLASÖR
```

OGM tabloları depoda yok, çünkü paylaşım koşulları belli değil.

## Bilinmesi gerekenler

- Öncelik olasılığı, ağırlıkların belirsizliğini anlatır. Yangın çıkma olasılığı değildir.
- Kayıt ile uydu arasındaki fark, kaydın yanlış olduğunu göstermez. İkisi farklı şeyleri sayar.
- Şırnak ve Hakkari hesaba girer, ama resmi kayıt ile uydu bu iki ilde uyuşmadığı için olasılık, sıra ve puanları bütün dosyalarda ve haritada boş bırakılır.
- Kodun lisansı GPL-3.0-only. Verinin koşulları ayrıdır: OpenStreetMap içeren tablolar ODbL ile paylaşılır, indirilen bölge sınırları ticari amaçla kullanılamaz. Ayrıntı: [data/LICENSES.md](data/LICENSES.md).
- Pakete girmeyenlerin listesi, nedenleriyle birlikte [README.md](README.md) içindedir.

Soru ve hata bildirimi için: 20231101071@ogr.msgsu.edu.tr ya da bu depoda bir "issue" açın.

Öteki belgeler İngilizcedir: [kullanım](docs/USER_GUIDE.md), [yöntem](docs/METHOD.md), [ham veri](docs/RAW_DATA.md).
