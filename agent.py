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
        akıs = feedparser.parse(url)
        toplanan_haberler += f"\n--- {kaynak_adi} ---\n"
        # Her kaynaktan en güncel 8 haberi alıyoruz
        for haber in akıs.entries[:8]:
            baslik = haber.get("title", "")
            ozet = haber.get("summary", "")
            link = haber.get("link", "")
            toplanan_haberler += f"Başlık: {baslik}\nÖzet: {ozet}\nLink: {link}\n\n"
            
    return toplanan_haberler

# 2. BEYİN: Haberleri Gemini'ye gönderip web sayfası raporu ürettiren fonksiyon
def rapor_olustur(ham_haberler):
    # GitHub Secrets'a eklediğin GEMINI_API_KEY'i otomatik olarak kasadan okur
    client = genai.Client()
    bugun = datetime.datetime.now().strftime("%d %B %Y")
    
    # Ajanın görev talimatı (Prompt) - Dili İngilizce istersen buradaki Türkçe ifadeleri değiştirebilirsin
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
    
    # Hızlı ve ücretsiz katmanda çok verimli olan Gemini 2.5 Flash modelini kullanıyoruz
    cevap = client.models.generate_content(
        model="gemini-3.0-flash",
        contents=talimat,
    )
    
    html_icerik = cevap.text.strip()
    # Eğer model yine de kod bloğu işareti koyduysa temizleyelim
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
