# 📚 NadirKitap Optimizer

Nadir Kitap'ta aradığınız kitapları en uygun fiyat ve satıcı kombinasyonuyla bulmanızı sağlayan akıllı optimizasyon aracı.

## ✨ Özellikler

- 🔍 **Akıllı Arama**: Kitap adı ve yazar ile hassas arama
- 🧮 **ILP Optimizasyonu**: Google OR-Tools ile matematiksel en iyi çözüm
- ⚡ **Paralel Tarama**: Çoklu thread ile hızlı sonuç
- 📊 **Satıcı Analizi**: Detaylı satıcı karşılaştırması
- 📥 **Excel Export**: Sonuçları Excel'e aktarma
- 🎨 **Modern UI**: Karanlık/Aydınlık tema desteği

## 🚀 Kullanım

1. Kitap listesini girin (her satıra bir kitap)
2. Format: `Kitap Adı - Yazar Adı` veya sadece `Kitap Adı`
3. Kargo ücretini ayarlayın
4. Optimizasyon modunu seçin
5. "Ara ve Optimize Et" butonuna tıklayın

## 🛠️ Kurulum (Lokal)

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 📦 Gereksinimler

- Python 3.9+
- Streamlit
- BeautifulSoup4
- Cloudscraper
- Google OR-Tools
- Pandas, NumPy

## 📝 Lisans

MIT License

---

**Not**: Bu araç sadece eğitim amaçlıdır. Lütfen nadirkitap.com kullanım şartlarına uygun şekilde kullanın.
