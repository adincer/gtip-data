# gtip-data

Türk Gümrük Tarife Cetveli, doğrudan kullanılabilir veri olarak: 12 haneli tüm GTİP kodları, Türkçe
tanımları, ölçü birimleri ve hiyerarşideki yerleri. [English](README.md)

Ticaret Bakanlığı cetveli, baskı için hazırlanmış yaklaşık 100 Excel dosyası olarak yayımlıyor. Bu
proje o dosyaları CSV, JSON ve SQLite biçimine çeviriyor.

| Yıl | 12 haneli kod | Durum |
| --- | --- | --- |
| [`data/2026`](data/2026) | 15.763 | 10781 sayılı Karar; 11 Temmuz 2026 tarihli 11507 sayılı Karar işlendi |
| [`data/2024`](data/2024) | 15.716 | 8040 sayılı Karar, 30 Aralık 2023'te yayımlandığı haliyle |

> Bu resmi bir kaynak veya hukuki görüş değildir. Beyanname vermeden önce
> [Resmî Gazete](https://www.resmigazete.gov.tr)'yi kontrol edin.

## Kullanım

Dosyaları `data/` klasöründen indirebilir veya paketi kurabilirsiniz:

```sh
pip install git+https://github.com/adincer/gtip-data
gtip-data show 8517.13
gtip-data search akilli saat
```

Aramada büyük/küçük harf, aksan ve ı/i farkı önemli değildir.

- `code` sütununu **metin olarak** açın. Excel sayı olarak okursa 01-09 fasıllarında baştaki sıfır
  silinir.
- `description` yalnızca o satırın metnidir ve çoğu zaman "Diğerleri" yazar. Pozisyondan başlayan tam
  tanım `full_description` sütunundadır.
- `unit` boşsa cetvelde ölçü birimi yerine `-` yazıyordur.

Sütunların tam açıklaması [İngilizce sayfada](README.md#get-the-data).

## Kapsam dışı

- **Vergi oranları.** Excel dosyalarındaki sütun 474 sayılı Kanun'daki hadlerdir. Cetvelin kendi
  açıklamasına göre uygulamada yalnızca pozisyon numarası, tanım ve ölçü birimi esas alınır.
- Bölüm ve fasıl notları ile ölçü birimi dipnotları.

## Katkı

Yıl içinde yayımlanan değişiklik kararları otomatik olarak yakalanmıyor. Yeni bir karar veya hata
görürseniz lütfen issue açın.
