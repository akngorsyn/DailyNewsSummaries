import os
import datetime
import feedparser
from google import genai

# 1. ARAÇ: BBC ve CNBC'den haberleri çeken fonksiyon
def haberleri_topla():
    kaynaklar = {
        "BBC World": "http://feeds.bbci.co.uk/news/world/rss.xml",
        "CNBC Economy & Business": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"
    }
    
    toplanan_haberler = ""
    for kaynak_adi, url in kaynaklar.items():
        akis = feedparser.parse(url)
        toplanan_haberler += f"\n--- {kaynak_adi} ---\n"
        for haber in akis.entries[:8]:
            baslik = haber.get("title", "")
            ozet = haber.get("summary", "")
            link = haber.get("link", "")
            toplanan_haberler += f"Başlık: {baslik}\nÖzet: {ozet}\nLink: {link}\n\n"
            
    return toplanan_haberler

# 2. BEYİN: Aktif modeli kendi bulup raporu üreten fonksiyon
def rapor_olustur(ham_haberler):
    client = genai.Client()
    bugun = datetime.datetime.now().strftime("%d %B %Y")
    
    talimat = f"""
    Sen deneyimli bir baş editörsün. Aşağıda BBC ve CNBC'den bugün ({bugun}) çekilmiş ham haberler var.
    Görevin: Bu haberleri analiz edip, bir insanın sabah kahvesini içerken 3 dakikada okuyabileceği çok net, akıcı ve Türkçe bir günlük rapor hazırlamak.
    
    Kurallar:
    - Haberleri mantıklı kategorilere ayır (Örn: Ekonomi & Piyasalar, Dünya Gündemi, Teknoloji).
    - Her haber için çarpıcı bir başlık, 2 cümlelik net bir özet, 1 cümlelik 'Neden Önemli?' notu ve orijinal kaynağa giden bir link ekle.
    - Çıktıyı DOĞRUDAN tam ve geçerli bir HTML5 sayfası olarak ver (içinde modern, göz yormayan, mobil uyumlu, ferah bir CSS tasarımı olsun).
    - HTML kodu dışında hiçbir açıklama metni veya markdown (```html gibi) ekleme.
    
    Ham Haberler:
    {ham_haberler}
    """

    # API'den hesaba açık olan modelleri otomatik listele
    aday_modeller = []
    for m in client.models.list():
        isim = m.name.lower()
        aksiyonlar = getattr(m, "supported_actions", None) or []
        if "flash" in isim and "generateContent" in aksiyonlar:
            # Görsel/ses/eski 1.5 modellerini ele
            if not any(x in isim for x in ["image", "audio", "tts", "1.5"]):
                aday_modeller.append(m.name)

    print("Bulunan aktif modeller:", aday_modeller)

    # En güncel modeller genelde listenin sonundadır, sondan başa doğru dene
    cevap = None
    for model_adi in reversed(aday_modeller):
        try:
            print(f"Denenen model: {model_adi}")
            cevap = client.models.generate_content(
                model=model_adi,
                contents=talimat,
            )
            print(f"Başarılı! Kullanılan model: {model_adi}")
            break
        except Exception as e:
            print(f"{model_adi} çalışmadı, sıradakine geçiliyor... ({e})")

    if cevap is None:
        raise RuntimeError("Hiçbir aktif Gemini modeli yanıt vermedi.")

    html_icerik = cevap.text.strip()
    if html_icerik.startswith("```html"):
        html_icerik = html_icerik[7:]
    if html_icerik.endswith("```"):
        html_icerik = html_icerik[:-3]
        
    return html_icerik.strip()

# 3. YAYIMCI: Her şeyi sırayla çalıştırıp index.html olarak kaydeden ana kısım
if __name__ == "__main__":
    print("Haberler toplanıyor...")
    haberler = haberleri_topla()
    
    print("Gemini raporu hazırlıyor...")
    html_rapor = rapor_olustur(haberler)
    
    with open("index.html", "w", encoding="utf-8") as dosya:
        dosya.write(html_rapor)
        
    print("Rapor başarıyla index.html olarak kaydedildi!")
