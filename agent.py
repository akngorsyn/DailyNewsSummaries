import os
import json
import glob
import datetime
import feedparser
from google import genai

# --- YARDIMCI: Çalışan en güncel Gemini Flash modelini otomatik bulan sistem ---
def gemini_calistir(client, talimat):
    aday_modeller = []
    for m in client.models.list():
        isim = m.name.lower()
        aksiyonlar = getattr(m, "supported_actions", None) or []
        if "flash" in isim and "generateContent" in aksiyonlar:
            if not any(x in isim for x in ["image", "audio", "tts", "1.5"]):
                aday_modeller.append(m.name)

    for model_adi in reversed(aday_modeller):
        try:
            cevap = client.models.generate_content(
                model=model_adi,
                contents=talimat,
            )
            print(f"Başarılı model: {model_adi}")
            return cevap.text.strip()
        except Exception as e:
            print(f"{model_adi} denendi, geçiliyor... ({e})")

    raise RuntimeError("Hiçbir aktif Gemini modeli yanıt vermedi.")

# --- ARAÇ 1: Son 3 günün arşivini okuyarak ajana HAFIZA kazandırır ---
def eski_basliklari_oku():
    os.makedirs("data", exist_ok=True)
    dosyalar = sorted(glob.glob("data/20*.json"), reverse=True)[:3]
    eski_basliklar = []

    for dosya_yolu in dosyalar:
        try:
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                veri = json.load(f)
                for haber in veri.get("haberler", []):
                    eski_basliklar.append(haber.get("baslik", ""))
        except Exception:
            continue

    if not eski_basliklar:
        return "Henüz arşivde eski haber yok."
    return "\n".join(f"- {b}" for b in eski_basliklar)

# --- ARAÇ 2: BBC ve CNBC'den güncel ham haberleri toplar ---
def haberleri_topla():
    kaynaklar = {
        "BBC World": "http://feeds.bbci.co.uk/news/world/rss.xml",
        "CNBC Economy & Business": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"
    }
    
    toplanan = ""
    for kaynak_adi, url in kaynaklar.items():
        akis = feedparser.parse(url)
        toplanan += f"\n--- {kaynak_adi} ---\n"
        # Küratörün geniş bir havuzdan seçebilmesi için her kaynaktan 15 haber çekiyoruz
        for haber in akis.entries[:15]:
            baslik = haber.get("title", "")
            ozet = haber.get("summary", "")
            link = haber.get("link", "")
            toplanan += f"Kaynak: {kaynak_adi} | Başlık: {baslik}\nÖzet: {ozet}\nLink: {link}\n\n"
            
    return toplanan

# --- AJAN 1: KÜRATÖR (Filtreleme, Tekrar Önleme ve Seçim) ---
def ajan_1_kurator(client, ham_haberler, eski_basliklar):
    print("Ajan 1 (Küratör) haberleri eliyor ve hafızayla karşılaştırıyor...")
    talimat = f"""
    Sen titiz bir Haber Küratörüsün. Görevin, aşağıdaki ham haber havuzundan SADECE bugün için gerçekten önemli ve yeni olan haberleri seçmek.

    KURALLAR:
    1. Aşağıdaki 'Önceki Günlerde Verilen Başlıklar' listesinde zaten işlenmiş olan olayları TEKRAR SEÇME (ancak olayda çok büyük yeni bir gelişme varsa seçebilirsin).
    2. Aynı konudan bahseden iki farklı haber varsa sadece daha kapsamlı olanı seç.
    3. Sabit bir sayı zorunluluğun yok. Gündem sakinse 4-5 haber, yoğunsa 10-12 haber seçebilirsin. Magazinsel veya önemsiz haberleri ele.
    4. Seçtiğin haberleri; Kaynak, Orijinal Başlık, Kısa İçerik ve Orijinal Link bilgilerini bozmadan temiz bir liste olarak yaz.

    Önceki Günlerde Verilen Başlıklar (Hafıza):
    {eski_basliklar}

    Bugünün Ham Haber Havuzu:
    {ham_haberler}
    """
    return gemini_calistir(client, talimat)

# --- AJAN 2: BAŞ EDİTÖR (Özetleme ve JSON Üretimi) ---
def ajan_2_editor(client, secilen_haberler, bugun):
    print("Ajan 2 (Baş Editör) raporu yazıyor ve JSON formatına çeviriyor...")
    talimat = f"""
    Sen deneyimli bir Baş Editörsün. Küratörün senin için seçtiği aşağıdaki haberleri, her yaştan insanın sabah kahvesiyle keyifle ve kolayca okuyabileceği net bir Türkçe bültene dönüştür.

    ÇIKTI KURALLARI:
    - SADECE geçerli bir JSON objesi döndür. Başında veya sonunda ```json gibi işaretler veya açıklama metni OLMASIN.
    - JSON yapısı birebir şu şablonda olmalı:
    {{
      "tarih": "{bugun}",
      "gunun_ozeti": "Bugünün gündemini özetleyen 1-2 cümlelik genel bir giriş notu.",
      "haberler": [
        {{
          "kategori": "Ekonomi & Piyasalar / Dünya Gündemi / Teknoloji / Bilim (uygun olanı seç)",
          "baslik": "Çarpıcı ve anlaşılır Türkçe başlık",
          "ozet": "Haberi çok net anlatan 2-3 cümlelik akıcı özet.",
          "neden_onemli": "Bu gelişmenin bizi veya dünyayı neden ilgilendirdiğini anlatan 1 cümle.",
          "kaynak": "BBC veya CNBC",
          "link": "Haberin orijinal linki"
        }}
      ]
    }}

    Küratörün Seçtiği Haberler:
    {secilen_haberler}
    """
    ham_json = gemini_calistir(client, talimat)
    
    # Model yine de kod bloğu işareti koyduysa temizle
    if ham_json.startswith("```json"):
        ham_json = ham_json[7:]
    elif ham_json.startswith("```"):
        ham_json = ham_json[3:]
    if ham_json.endswith("```"):
        ham_json = ham_json[:-3]
        
    return json.loads(ham_json.strip())

# --- ARŞİV YÖNETİCİSİ: JSON dosyasını ve kataloğu (index.json) kaydeder ---
def arsivi_kaydet(rapor_verisi, bugun):
    os.makedirs("data", exist_ok=True)
    
    # 1. Günün dosyasını kaydet (Örn: data/2026-12-01.json)
    dosya_yolu = f"data/{bugun}.json"
    with open(dosya_yolu, "w", encoding="utf-8") as f:
        json.dump(rapor_verisi, f, ensure_ascii=False, indent=2)
    print(f"Günün raporu kaydedildi: {dosya_yolu}")

    # 2. Katalog dosyasını (data/index.json) güncelle (En yeni tarih en üstte)
    tum_dosyalar = glob.glob("data/20*.json")
    tarihler = sorted(
        [os.path.basename(d).replace(".json", "") for d in tum_dosyalar],
        reverse=True
    )
    with open("data/index.json", "w", encoding="utf-8") as f:
        json.dump(tarihler, f, ensure_ascii=False, indent=2)
    print(f"Arşiv kataloğu güncellendi. Toplam gün: {len(tarihler)}")

# --- ANA ÇALIŞMA AKIŞI ---
if __name__ == "__main__":
    client = genai.Client()
    bugun = datetime.datetime.now().strftime("%Y-%m-%d")

    eski_basliklar = eski_basliklari_oku()
    ham_haberler = haberleri_topla()
    
    # Çoklu Ajan Zinciri: Ajan 1 -> Ajan 2
    secilenler = ajan_1_kurator(client, ham_haberler, eski_basliklar)
    rapor_json = ajan_2_editor(client, secilenler, bugun)
    
    arsivi_kaydet(rapor_json, bugun)
    print("Tüm çoklu ajan akışı başarıyla tamamlandı!")
        dosya.write(html_rapor)
        
    print("Rapor başarıyla index.html olarak kaydedildi!")
