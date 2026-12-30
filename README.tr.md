# Wildfire Priority (Türkçe özet)

Ölçütlerin ağırlığı kesin bilinmediğinde bölgeleri yangın önleme için sıralayan bir yazılım. Bölge tablolarından altı ölçüt hesaplar, ağırlıkları yayımlanmış çalışmalardan 2.000 kez çeker ve her bölgenin çekilişlerin yüzde kaçında ilk yüzde 10'a girdiğini yazar. Yanında bir harita ve endeks kurma aracı vardır.

Depoda Avrupa Birliği ve Türkiye'nin NUTS-3 bölgeleri (Türkiye'de 81 il) için hazır tablolar bulunur.

## Kurmak ve çalıştırmak

Python 3.10 ya da üstü gerekir. Depo klasöründe:

```
pip install .
wildfire-priority run
```

Komut yaklaşık on saniye sürer. Tabloları `results/` klasörüne yazar ve her sayıyı `data/reference/` içindeki örnek çıktıyla karşılaştırır. Kurulum doğruysa 104 öncelikli bölge ve bütün satırlarda "same" görünür. Bu 104'e, kendi sonucu gizlenen Şırnak ile Hakkari de dahildir.

Harita için bölge sınırları bir kez Eurostat GISCO'dan indirilir:

```
wildfire-priority borders
```

Sonra `map/index.html` dosyası tarayıcıda açılır, internet gerekmez. Sınırlar depoda yok, çünkü kullanım koşulları dosyayı başkasına vermeyi kapsamıyor.

## Bilinmesi gerekenler

- Olasılık, ağırlıkların belirsizliğini anlatır. Yangın çıkma olasılığı değildir.
- Şırnak ve Hakkari hesaba girer, ama resmi kayıt ile uydu bu iki ilde uyuşmadığı için olasılık, sıra ve puanları bütün dosyalarda ve haritada boş bırakılır.
- Sistem yalnız CSV dosyalarıyla çalışır, veritabanı istemez.
- Kodun lisansı GPL-3.0-only. Verinin koşulları ayrıdır: OpenStreetMap içeren tablolar ODbL ile paylaşılır, indirilen bölge sınırları ticari amaçla kullanılamaz. Ayrıntı: [data/LICENSES.md](data/LICENSES.md).
- Pakete bilerek alınmayanların listesi [README.md](README.md) içindedir.

Soru ve hata bildirimi için: 20231101071@ogr.msgsu.edu.tr ya da bu depoda bir "issue" açın.

Öteki belgeler İngilizcedir: [kullanım](docs/USER_GUIDE.md), [yöntem](docs/METHOD.md), [ham veri](docs/RAW_DATA.md).
