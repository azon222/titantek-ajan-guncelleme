# -*- coding: utf-8 -*-
"""TITANTEK AJAN MERKEZI - Kahramankazan Ihtiyac Tarama Sistemi"""
import json, os, sys, time, threading, random, re, html, hashlib, webbrowser, shutil, subprocess
import urllib.request, urllib.parse, xml.etree.ElementTree as ET
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
if os.path.basename(BASE).lower() == "guncel":   # guncellemeden yuklendiyse veriler ana klasorde
    BASE = os.path.dirname(BASE)
RES = getattr(sys, "_MEIPASS", BASE)
WEB = os.path.join(RES, "web")
AYAR_F = os.path.join(BASE, "ayarlar.json")
BULUNAN_F = os.path.join(BASE, "bulunanlar.json")
PORT = 8765
SUNUCU = os.name != "nt" and not os.environ.get("DISPLAY")  # ekransiz Linux sunucu
SURUM = 34

VARSAYILAN_AYAR = {
    "uzak_erisim": True,
    "uzak_sifre": str(random.randint(100000, 999999)),
    "link_kanali": "titantek-link-" + hashlib.md5((str(time.time()) + "L").encode()).hexdigest()[:10],
    "bolge": ["Kahramankazan", "Kahramankazan OSB", "Saray", "Ankara"],
    "telefon_bildirim_kanali": "titantek-ajan-" + hashlib.md5(str(time.time()).encode()).hexdigest()[:8],
    "tarama_araligi_dakika": 10,
    "sadece_son_gun": 1,
    "ses": True,
    "otomatik_katil": True,
    "gunluk_katilma_limiti": 6,
    "web_gun": 7,
}

# BIREYSEL MUSTERI (sahis) ilanlari - sadece BUGUN, sadece ILETISIM BILGISI OLANLAR.
# Kurumsal, resmi kanal, belediye, ihale, EKAP, is ilani -> elenir.
TURKIYE = ["Türkiye", "İstanbul", "Bursa", "Konya", "Kayseri", "İzmir", "Denizli", "Gaziantep", "Kahramanmaraş",
           "Kocaeli", "Ankara", "Antalya", "Adana", "Eskişehir", "Manisa", "Tekirdağ", "Samsun", "Trabzon"]
ANKARA = None  # None = ayarlardaki bolge (Kahramankazan / Ankara)

# (id, ad, renk, kapsam, sorgular)  kapsam: ANKARA veya TURKIYE
_TANIM = [
    # --- ELEKTRIK & ENERJI (Kahramankazan/Ankara) ---
    ("ELEKTRIKCI", "Elektrikçi Arayan", "#ff2a2a", ANKARA, ['{b} elektrikçi arıyorum', '{b} acil elektrikçi lazım', 'Ankara elektrikçi tavsiye eder misiniz {b}']),
    ("TESISAT", "Ev Tesisatı", "#ff5a1f", ANKARA, ['{b} ev elektrik tesisatı yaptırmak istiyorum', '{b} tesisat yenilemek istiyorum usta']),
    ("ARIZA", "Arıza Avcısı", "#ff8a00", ANKARA, ['{b} elektrik arızası usta lazım', '{b} sigorta atıyor elektrikçi', '{b} kaçak akım arıza usta arıyorum']),
    ("PANO", "Pano Montajı", "#ffb000", ANKARA, ['{b} sigorta kutusu pano değiştirmek istiyorum', '{b} elektrik panosu yaptırmak istiyorum']),
    ("AYDINLATMA", "Aydınlatma", "#ffd84a", ANKARA, ['{b} bahçe aydınlatma yaptırmak istiyorum', '{b} led aydınlatma montaj usta arıyorum', '{b} dükkan aydınlatma yaptırmak']),
    ("KABLO", "Kablo & Tava", "#ffe082", ANKARA, ['{b} kablo tavası montajı yaptırmak', '{b} trifaze elektrik çektirmek istiyorum', '{b} atölye kablo çekimi usta']),
    ("ENERJI", "Enerji İzleme", "#c6ff00", TURKIYE, ['{b} enerji izleme sistemi kurdurmak istiyorum', '{b} elektrik tüketimi takip sistemi arıyorum']),
    ("GES", "GES / Güneş", "#7dff4a", ANKARA, ['{b} güneş paneli kurdurmak istiyorum', '{b} bağ evi güneş enerjisi kurulum', '{b} çatı GES ev teklif istiyorum']),
    ("ZEMIN", "Epoksi Zemin", "#c0c0c0", ANKARA, ['{b} epoksi zemin yaptırmak istiyorum', '{b} garaj zemin kaplama usta arıyorum', '{b} beton silim yaptırmak istiyorum']),
    # --- ENDUSTRIYEL OTOMASYON (TUM TURKIYE) ---
    ("PLC", "PLC Programlama", "#ff1744", TURKIYE, ['{b} PLC programlayacak kişi arıyorum', '{b} PLC programcı lazım acil', '{b} Siemens PLC programı yazdırmak istiyorum']),
    ("HMI", "HMI Ekran", "#ff4081", TURKIYE, ['{b} HMI ekran tasarımı yaptırmak', '{b} operatör paneli programlama arıyorum']),
    # --- SCADA EKIBI (guclendirilmis) ---
    ("SCADA", "SCADA Sistemleri", "#f50057", TURKIYE, ['{b} SCADA yazılımı yaptırmak istiyorum', '{b} SCADA sistemi kurdurmak istiyorum', '{b} SCADA yazacak kişi arıyorum']),
    ("SCADA_URETIM", "SCADA Üretim Takip", "#ff2e63", TURKIYE, ['{b} üretim takip sistemi arıyorum fabrika', '{b} OEE makine verimlilik takibi yaptırmak',
                                                                '{b} makine duruş takip ekranı', '{b} üretim sayacı ekranı yaptırmak']),
    ("SCADA_UZAK", "SCADA Uzaktan İzleme", "#ff5c8a", TURKIYE, ['{b} uzaktan izleme sistemi yaptırmak tesis', '{b} telefondan makine takibi yaptırmak',
                                                               '{b} tank seviye uzaktan izleme', '{b} sıcaklık takip alarm sistemi kurdurmak']),
    ("SCADA_SU", "SCADA Su & Pompa", "#00bfa5", TURKIYE, ['{b} pompa istasyonu otomasyon SCADA', '{b} kuyu pompası uzaktan kontrol yaptırmak',
                                                         '{b} arıtma tesisi otomasyon arıyorum', '{b} sulama pompası otomasyon']),
    ("SCADA_ENERJI", "SCADA Enerji", "#ffea00", TURKIYE, ['{b} enerji analizörü SCADA takip', '{b} trafo jeneratör uzaktan izleme', '{b} GES izleme SCADA yaptırmak']),
    ("SCADA_REV", "SCADA Güncelleme & Arıza", "#ff8a80", TURKIYE, ['{b} WinCC proje güncelleme arıyorum', '{b} mevcut SCADA arıza destek',
                                                                  '{b} eski SCADA bilgisayarı değişim', '{b} SCADA yazılımı çöktü destek']),
    ("SCADA_FORUM", "SCADA Forum Gözcüsü", "#ffcdd2", TURKIYE, ['site:elektrikport.com SCADA yaptırmak', 'site:donanimhaber.com PLC SCADA proje yaptırmak',
                                                               'site:sahibinden.com PLC programlama', 'site:r10.net SCADA yazılım', 'site:r10.net PLC programcı']),
    ("MAKINE", "Sıfırdan Makine Otomasyonu", "#d50000", TURKIYE, ['{b} makine otomasyonu yaptırmak istiyorum', '{b} özel makine yaptırmak istiyorum otomasyon']),
    ("REVIZYON", "Makine Revizyonu", "#ff6e40", TURKIYE, ['{b} eski makine revizyon usta arıyorum', '{b} makine modernizasyon yaptırmak', '{b} makine elektrik arızası usta arıyorum']),
    ("AHSAP", "Ahşap Makineleri", "#a1887f", TURKIYE, ['{b} ahşap makinesi otomasyon', '{b} CNC ebatlama makinesi arıza usta', '{b} mobilya makinesi elektrik arıza']),
    ("FABRIKA", "Fabrika Otomasyonu", "#ff3d00", TURKIYE, ['{b} fabrika otomasyon firması arıyorum', '{b} üretim hattı otomasyon yaptırmak']),
    ("KONVEYOR", "Konveyör", "#ff9e80", TURKIYE, ['{b} konveyör yaptırmak istiyorum', '{b} bant konveyör otomasyon arıyorum']),
    ("ROLE", "Zaman Röleleri", "#ffab40", TURKIYE, ['{b} zaman rölesi pano usta lazım', '{b} zamanlayıcı otomasyon panosu yaptırmak']),
    ("TARTIM", "Tartım & Adet Sayma", "#ffd180", TURKIYE, ['{b} kantar tartım sistemi arıyorum', '{b} tartarak adet sayma sistemi', '{b} terazi ile parça sayım programı']),
    # --- YAZILIM & YAPAY ZEKA (TUM TURKIYE) ---
    ("MASAUSTU", "Masaüstü Yazılım", "#40c4ff", TURKIYE, ['{b} masaüstü program yazdırmak istiyorum', '{b} özel yazılım yaptırmak istiyorum işletme']),
    ("WEB", "Web Yazılım", "#00b0ff", TURKIYE, ['{b} web yazılım yaptırmak istiyorum', '{b} web tabanlı program yaptırmak']),
    ("MOBIL", "Mobil Uygulama", "#0091ea", TURKIYE, ['{b} mobil uygulama yaptırmak istiyorum', '{b} android uygulama yazdırmak istiyorum']),
    ("YAPAYZEKA", "Yapay Zekâ Ajanları", "#18ffff", TURKIYE, ['{b} yapay zeka asistanı yaptırmak istiyorum', '{b} yapay zeka otomasyonu işletme', '{b} sesli asistan yaptırmak']),
    ("STOK", "Stok & Envanter", "#84ffff", TURKIYE, ['{b} stok takip programı yaptırmak istiyorum', '{b} envanter programı arıyorum küçük işletme']),
    ("SUNUCU", "Merkezi Cihaz Yönetimi", "#4fc3f7", TURKIYE, ['{b} sunucu tabanlı cihaz yönetimi', '{b} uzaktan cihaz kontrol yazılımı yaptırmak']),
    # --- GUVENLIK & PERSONEL ---
    ("KAMERA", "CCTV / IP Kamera", "#00e5ff", ANKARA, ['{b} güvenlik kamerası taktırmak istiyorum', '{b} kamera kurulumu yapan arıyorum']),
    ("ALARM", "Alarm Sistemleri", "#26c6da", ANKARA, ['{b} alarm sistemi kurdurmak istiyorum', '{b} hırsız alarmı taktırmak']),
    ("KARTLI", "Kartlı Kapı Geçiş", "#b06bff", ANKARA, ['{b} kartlı kapı sistemi apartman', '{b} turnike kartlı geçiş arıyorum', '{b} otomatik bahçe kapısı motoru taktırmak']),
    # --- PDKS ARASTIRMA EKIBI (TUM TURKIYE) ---
    ("PDKS1", "PDKS Araştırmacı 1", "#e040fb", TURKIYE, ['{b} PDKS sistemi önerisi', '{b} personel takip sistemi tavsiye', '{b} mesai takip cihazı arıyorum']),
    ("PDKS2", "PDKS Araştırmacı 2", "#d500f9", TURKIYE, ['{b} kartlı giriş çıkış sistemi arıyorum', '{b} parmak izi mesai cihazı öneri', '{b} personel devam kontrol sistemi fiyat']),
    ("PDKS3", "PDKS Araştırmacı 3", "#aa00ff", TURKIYE, ['{b} işçi giriş çıkış takibi nasıl yapılır', '{b} puantaj sistemi arıyorum fabrika', '{b} yüz tanıma personel takip öneri']),
    # --- AKILLI YASAM (TUM TURKIYE) ---
    ("AKILLIEV", "Akıllı Ev", "#ce93d8", TURKIYE, ['{b} akıllı ev sistemi kurdurmak istiyorum', '{b} akıllı ev otomasyonu fiyat', '{b} evimi akıllı ev yapmak istiyorum']),
    ("AKILLIEV2", "Akıllı Ev Aydınlatma/Priz", "#ba68c8", TURKIYE, ['{b} akıllı priz akıllı anahtar kurulum', '{b} telefondan kontrol ışık sistemi yaptırmak', '{b} akıllı perde motoru taktırmak']),
    ("VILLA", "Villa Otomasyonu", "#9c27b0", TURKIYE, ['{b} villa otomasyonu yaptırmak istiyorum', '{b} villa akıllı ev sistemi']),
    ("SERA", "Sera Otomasyonu", "#66bb6a", TURKIYE, ['{b} sera otomasyonu kurdurmak', '{b} sera sulama otomasyon arıyorum', '{b} sera ısıtma kontrol sistemi']),
    ("SIGINAK", "Sığınak Otomasyonu", "#8d6e63", TURKIYE, ['{b} sığınak havalandırma otomasyon', '{b} sığınak yaptırmak elektrik sistemi']),
    ("ISITMA", "Isıtma & Havalandırma", "#ff7043", TURKIYE, ['{b} havalandırma otomasyonu yaptırmak', '{b} kümes ahır havalandırma otomasyon', '{b} ısıtma kontrol paneli yaptırmak']),
    # --- NETWORK & HABERLESME ---
    ("NETWORK", "Network Altyapı", "#29b6f6", ANKARA, ['{b} internet altyapı kablolama usta arıyorum', '{b} ağ kablosu çekecek usta']),
    ("FIBER", "Fiber Optik", "#03a9f4", ANKARA, ['{b} fiber optik çektirmek istiyorum', '{b} fiber kablo ek yapacak usta']),
    ("KABINET", "Sunucu & Kabinet", "#0288d1", ANKARA, ['{b} sunucu odası kabinet kurulum', '{b} rack kabin kurulumu']),
    ("IOT", "IoT / M2M", "#4dd0e1", TURKIYE, ['{b} uzaktan cihaz takip IoT yaptırmak', '{b} M2M uzaktan izleme sistemi']),
    # --- ELEKTRONIK & URUN ---
    ("GOMULU", "Gömülü Sistem", "#aed581", TURKIYE, ['{b} gömülü yazılım programlayacak kişi arıyorum', '{b} Arduino projesi yaptırmak istiyorum']),
    ("CIHAZ", "Elektronik Cihaz Geliştirme", "#9ccc65", TURKIYE, ['{b} elektronik kart tasarımı yaptırmak', '{b} prototip cihaz geliştirme arıyorum']),
    # --- SOSYAL / FORUM ---
    ("FORUM", "Forum & Sosyal", "#ffffff", ANKARA, ['site:sahibinden.com {b} elektrikçi arıyorum', 'site:donanimhaber.com elektrikçi Ankara',
                                                    'site:eksisozluk.com Ankara elektrikçi tavsiye', 'site:facebook.com {b} elektrikçi arıyorum',
                                                    'site:instagram.com {b} elektrikçi', 'site:x.com {b} elektrikçi']),
]
# ---- Surum 3: SEKTOR ve SORU KALIBI ajanlari (brans arastirmasi genisletildi) ----
_KALIP = ["{k} yaptırmak istiyorum", "{k} kim yapar", "{k} tavsiye eder misiniz", "{k} fiyat teklifi almak istiyorum", "{k} bilen var mı"]
_SEKTOR = [
    # (id, ad, renk, konular)
    ("S_TEKSTIL", "Tekstil Sektörü", "#ff5252", ["tekstil makinesi otomasyon", "boyahane otomasyon", "ram makinesi pano revizyon", "iplik makinesi PLC"]),
    ("S_GIDA", "Gıda Sektörü", "#ffab91", ["gıda fabrikası otomasyon", "paketleme makinesi PLC", "dolum makinesi otomasyon", "soğuk hava deposu sıcaklık takip"]),
    ("S_MOBILYA", "Mobilya Sektörü", "#bcaaa4", ["mobilya atölyesi makine otomasyon", "kenar bantlama makinesi arıza", "ebatlama makinesi PLC"]),
    ("S_OTOMOTIV", "Otomotiv Yan Sanayi", "#90a4ae", ["pres otomasyon", "kaynak robotu hücresi PLC", "test standı otomasyon"]),
    ("S_PLASTIK", "Plastik & Enjeksiyon", "#80deea", ["enjeksiyon makinesi otomasyon", "plastik makine arıza PLC", "ekstruder otomasyon"]),
    ("S_METAL", "Metal & Döküm", "#b0bec5", ["sac büküm makinesi otomasyon", "fırın sıcaklık kontrol pano", "döküm otomasyon"]),
    ("S_AMBALAJ", "Ambalaj & Matbaa", "#ce93d8", ["ambalaj makinesi PLC", "matbaa makinesi otomasyon", "etiketleme makinesi otomasyon"]),
    ("S_TARIM", "Tarım & Hayvancılık", "#a5d6a7", ["süt sağım otomasyon", "yem karma otomasyon", "kümes otomasyon", "damla sulama otomasyon"]),
    ("S_MERMER", "Mermer & Taş", "#eeeeee", ["mermer kesim makinesi otomasyon", "taş kesme makinesi PLC"]),
    ("S_KIMYA", "Kimya & Boya", "#fff59d", ["dozajlama otomasyon", "karıştırıcı tank otomasyon", "boya fabrikası otomasyon"]),
    # PDKS sektor
    ("P_SANTIYE", "PDKS Şantiye", "#ea80fc", ["şantiye puantaj sistemi", "şantiye personel giriş çıkış takibi"]),
    ("P_RESTORAN", "PDKS Restoran/Otel", "#e040fb", ["restoran personel mesai takip", "otel personel giriş çıkış sistemi"]),
    ("P_OKUL", "PDKS Okul/Kurs", "#d500f9", ["okul personel kartlı giriş", "dershane öğrenci kartlı giriş sistemi"]),
    ("P_SAGLIK", "PDKS Sağlık", "#aa00ff", ["klinik personel takip sistemi", "hastane personel kartlı geçiş"]),
    ("P_SITE", "PDKS Site/Apartman", "#b388ff", ["site girişi kartlı geçiş", "apartman kartlı kapı sistemi", "site plaka tanıma bariyer"]),
    ("P_ATOLYE", "PDKS Küçük İşletme", "#8c9eff", ["küçük işletme mesai takip programı", "atölye işçi giriş çıkış takibi", "parmak izi mesai cihazı"]),
    # Epoksi sektor
    ("E_OTOPARK", "Epoksi Otopark/Garaj", "#e0e0e0", ["otopark epoksi zemin", "garaj zemin kaplama", "kapalı otopark zemin boyası"]),
    ("E_DEPO", "Epoksi Depo/Fabrika", "#bdbdbd", ["depo zemin epoksi", "fabrika zemin kaplama", "atölye zemin boyası"]),
    ("E_GIDA", "Epoksi Gıda/Mutfak", "#9e9e9e", ["mutfak zemin epoksi", "gıda üretim alanı zemin kaplama", "soğuk oda zemin kaplama"]),
    ("E_SHOWROOM", "Epoksi Mağaza/Showroom", "#f5f5f5", ["showroom epoksi zemin", "mağaza zemin kaplama", "3D epoksi zemin"]),
    ("E_SILIM", "Beton Silim / Helikopter", "#757575", ["beton silim", "helikopter perdah", "beton zemin parlatma"]),
    # Yazilim sektor
    ("Y_ERP", "Yazılım ERP/Ön Muhasebe", "#40c4ff", ["küçük işletme ERP programı", "ön muhasebe programı özel", "üretim planlama programı"]),
    ("Y_SIPARIS", "Yazılım Sipariş/Servis", "#00b0ff", ["sipariş takip programı", "teknik servis takip programı", "randevu programı"]),
    ("Y_BARKOD", "Yazılım Barkod/Depo", "#0091ea", ["barkodlu stok programı", "depo yönetim programı", "el terminali stok sayım"]),
    ("Y_OTOMASYON", "Yazılım Süreç Otomasyonu", "#18ffff", ["excel otomasyon programı", "iş süreçleri otomasyonu yazılım", "yapay zeka chatbot işletme"]),
    ("Y_WEB", "Yazılım Web/Panel", "#84ffff", ["yönetim paneli yaptırmak", "müşteri takip sistemi CRM", "web tabanlı takip programı"]),
    # Akilli ev / guvenlik / GES
    ("A_EV", "Akıllı Ev (Yeni Ev)", "#ce93d8", ["yeni eve akıllı ev sistemi", "akıllı ev paketi kurulumu", "akıllı termostat kombi kontrol"]),
    ("A_GUVENLIK", "Akıllı Güvenlik", "#26c6da", ["ev kamera alarm paketi", "iş yeri kamera sistemi", "uzaktan izlenebilir kamera"]),
    ("G_GES", "GES Kurulum", "#7dff4a", ["çatı güneş paneli kurulumu", "fabrika çatı GES", "tarımsal sulama güneş paneli", "inverter arızası"]),
    ("G_BAKIM", "GES Bakım/Arıza", "#64dd17", ["güneş paneli bakım", "GES verim düşüklüğü", "inverter değişimi"]),
]
for i_, ad_, rk_, konular_ in _SEKTOR:
    _TANIM.append((i_, ad_, rk_, TURKIYE, [k.replace("{k}", kn) for kn in konular_ for k in random.sample(_KALIP, 1)] +
                   ["{b} " + kn for kn in konular_]))
_TANIM += [
    ("F_TECHNOPAT", "Technopat Forum", "#ff9800", TURKIYE, ['site:technopat.net elektrikçi tavsiye', 'site:technopat.net akıllı ev kurulum tavsiye',
                                                          'site:technopat.net kamera sistemi önerisi', 'site:technopat.net güneş paneli tavsiye']),
    ("F_DH", "DonanımHaber Forum", "#ffa726", TURKIYE, ['site:forum.donanimhaber.com elektrikçi önerisi', 'site:forum.donanimhaber.com kamera sistemi kurulum',
                                                       'site:forum.donanimhaber.com akıllı ev', 'site:forum.donanimhaber.com güneş enerjisi kurulum']),
    ("F_R10", "R10 İş Verenler", "#ffb74d", TURKIYE, ['site:r10.net yazılım yaptırılacak', 'site:r10.net program yaptırmak istiyorum',
                                                     'site:r10.net stok programı yaptırılacak', 'site:r10.net otomasyon yazılımı']),
    ("F_EP", "ElektrikPort / Mühendis", "#ffcc80", TURKIYE, ['site:elektrikport.com PLC proje yaptırmak', 'site:muhendisforum.net PLC yaptırmak',
                                                            'site:elektrikport.com pano yaptırmak']),
    ("F_EKSI", "Ekşi / Sosyal", "#ffe0b2", TURKIYE, ['site:eksisozluk.com elektrikçi tavsiye', 'site:eksisozluk.com akıllı ev tavsiye',
                                                    'site:eksisozluk.com güneş paneli kurulumu', 'site:eksisozluk.com epoksi zemin']),
    ("F_SIKAYET", "Şikayet → Fırsat", "#ef9a9a", TURKIYE, ['site:sikayetvar.com kamera sistemi kurulum', 'site:sikayetvar.com pdks',
                                                          'site:sikayetvar.com güneş paneli kurulum firma', 'site:sikayetvar.com otomasyon firması']),
    ("F_BIONLUK", "Freelance Talepler", "#80cbc4", TURKIYE, ['site:bionluk.com yazılım yaptırmak istiyorum', 'site:bionluk.com otomasyon',
                                                            'site:upwork.com PLC programming Turkey', 'site:freelancer.com PLC SCADA']),
    ("F_YOUTUBE", "YouTube Yorumları", "#ff5252", TURKIYE, ['site:youtube.com PLC kursu yorum yaptırmak', 'site:youtube.com epoksi zemin uygulama Ankara',
                                                           'site:youtube.com akıllı ev kurulum fiyat']),
]
AJANLAR = [{"id": i, "ad": ad, "renk": rk, "bolgeler": kp, "sorgular": sq} for i, ad, rk, kp, sq in _TANIM]

# ===================== KURUMSAL FIRSAT AJANLARI =====================
# (id, ad, renk, sinyal, onerilen hizmet, sorgular)  {b} = bolge
_KURUMSAL = [
    ("K_BAKIM", "Kurumsal: Elektrik Bakım İlanı", "#ff1744", "İş ilanı", "Dışarıdan elektrik bakım/arıza anlaşması (kadro yerine)",
     ['site:kariyer.net "elektrik bakım" {b}', 'site:tr.indeed.com "elektrik bakım teknisyeni" {b}', 'site:linkedin.com/jobs "elektrik bakım" {b}',
      'site:secretcv.com "elektrik teknisyeni" {b}', 'site:yenibiris.com "bakım teknisyeni" {b}']),
    ("K_OTOMASYON", "Kurumsal: Otomasyon İlanı", "#f50057", "İş ilanı", "PLC/SCADA/HMI proje ve bakım hizmeti",
     ['site:kariyer.net "otomasyon" mühendisi {b}', 'site:kariyer.net PLC {b}', 'site:tr.indeed.com "otomasyon teknisyeni" {b}',
      'site:linkedin.com/jobs "otomasyon mühendisi" {b}', 'site:kariyer.net "bakım mühendisi" {b}']),
    ("K_PDKS", "Kurumsal: İK / Puantaj İlanı", "#d500f9", "İş ilanı", "PDKS — kartlı personel devam ve puantaj sistemi",
     ['site:kariyer.net "puantaj" {b}', 'site:kariyer.net "insan kaynakları" fabrika {b}', 'site:tr.indeed.com "puantaj elemanı" {b}',
      'site:kariyer.net "personel ve idari işler" {b}']),
    ("K_GUVENLIK", "Kurumsal: Güvenlik İlanı", "#00e5ff", "İş ilanı", "Kamera, turnike, kartlı geçiş ve plaka tanıma bariyer",
     ['site:kariyer.net "güvenlik görevlisi" fabrikamızda {b}', 'site:kariyer.net "bekçi" fabrika {b}', 'site:tr.indeed.com "fabrikamızda çalışacak güvenlik" {b}',
      'site:kariyer.net "santral" "güvenlik" üretim {b}']),
    ("K_IT", "Kurumsal: Bilgi İşlem İlanı", "#29b6f6", "İş ilanı", "Network, fiber, sunucu kabini, özel yazılım",
     ['site:kariyer.net "bilgi işlem" {b}', 'site:kariyer.net "network" uzmanı {b}', 'site:tr.indeed.com "bilgi işlem sorumlusu" {b}']),
    ("K_DEPO", "Kurumsal: Depo / Stok İlanı", "#84ffff", "İş ilanı", "Barkodlu stok/envanter ve tartımlı sayım yazılımı",
     ['site:kariyer.net "depo sorumlusu" {b}', 'site:kariyer.net "stok kontrol" {b}', 'site:tr.indeed.com "depo sorumlusu" {b}']),
    ("K_YATIRIM", "Kurumsal: Yeni Yatırım", "#ffd740", "Yatırım", "Yeni tesis paketi: elektrik tesisatı, pano, aydınlatma, kamera, PDKS, GES",
     ['{b} yeni fabrika yatırımı', '{b} OSB temel atma töreni', '{b} fabrika kapasite artışı yatırım', '{b} yeni üretim tesisi açıldı',
      '{b} yatırım teşvik belgesi fabrika', '{b} OSB yeni tesis inşaat']),
    ("K_GES", "Kurumsal: GES Yatırımı", "#76ff03", "Yatırım", "Fabrika çatı GES kurulumu ve bakım",
     ['{b} fabrika çatı GES yatırımı', '{b} OSB güneş enerjisi santrali kurulacak', '{b} sanayi çatı güneş paneli yatırım']),
    ("K_OSB", "Kurumsal: OSB Firmaları", "#ff9100", "OSB firması", "Tanışma: katalog + ücretsiz keşif teklifi",
     ['"OSTİM" "San. ve Tic." üretim Ankara', '"İvedik OSB" "Ltd. Şti." fabrika', '"Sincan OSB" "A.Ş." fabrika üretim',
      '"Kahramankazan" "San. Tic." fabrika', '"Saray" Kahramankazan "A.Ş." fabrika', '"Başkent OSB" "San. ve Tic." üretim',
      '"Anadolu OSB" Ankara "A.Ş." fabrika', '"ASO 1. OSB" "San. Tic." fabrika']),
]
# DOGRUDAN KURUMSAL TALEP: firmalarin kendi yazdigi ihtiyac (ozel sektor teklif daveti / tedarikci arayisi). Resmi ihale haric.
_KONULAR = [("otomasyon", "PLC/SCADA otomasyon projesi"), ("PLC", "PLC programlama/revizyon"), ("elektrik tesisatı", "Elektrik tesisatı ve pano"),
            ("pano", "Elektrik panosu imalatı"), ("kamera sistemi", "Kamera/CCTV sistemi"), ("personel takip", "PDKS sistemi"),
            ("turnike", "Turnike/kartlı geçiş"), ("güneş enerjisi", "Çatı GES kurulumu"), ("epoksi zemin", "Epoksi zemin kaplama"),
            ("yazılım", "Özel yazılım"), ("network altyapı", "Network/fiber altyapı"), ("makine revizyonu", "Makine revizyonu/otomasyonu")]
_KALIPLAR = ['"teklif vermek isteyen firmalar" {k}', '"tedarikçi arıyoruz" {k}', '"firma arıyoruz" {k}', '"çözüm ortağı arıyoruz" {k}',
             '"teklif talep" {k} firma', '"hizmet alımı yapılacaktır" {k} -site:ekap.kik.gov.tr -site:ilan.gov.tr', '"satın alma" "teklif" {k} fabrika',
             'site:linkedin.com/posts "{k}" "teklif"', 'site:linkedin.com/posts "{k}" "tedarikçi"']
for i_, (k_, hz_) in enumerate(_KONULAR):
    _KURUMSAL.append(("KT_%d" % i_, "Kurumsal Talep: " + k_.title(), "#ffea00", "Doğrudan talep", hz_,
                      [kal.replace("{k}", k_) + " {b}" for kal in _KALIPLAR]))
KURUMSAL_AJANLAR = [{"id": i, "ad": ad, "renk": rk, "bolgeler": TURKIYE, "sorgular": sq, "kurumsal": True, "sinyal": sg, "hizmet": hz}
                    for i, ad, rk, sg, hz, sq in _KURUMSAL]
AJANLAR += KURUMSAL_AJANLAR

# Musteri TALEBI oldugunu gosteren (1. agiz) ifadeler - en az biri sart
TURKIYE = ["Türkiye", "İstanbul", "Bursa", "Konya", "Kayseri", "İzmir", "Denizli", "Gaziantep", "Kahramanmaraş", "Kocaeli", "Ankara"]

TALEP_KELIME = ["tavsiye", "arıyorum", "arıyoruz", "lazım", "yaptırmak istiyorum", "yaptırmak istiyoruz", "kurdurmak istiyorum",
                "taktırmak istiyorum", "çektirmek istiyorum", "tavsiye eder", "önerebilir", "önerir misiniz", "bilen var mı",
                "bilen varmı", "kim yapar", "kim yapıyor", "ihtiyacım var", "ihtiyacımız var", "teklif istiyorum",
                "fiyat alabilir miyim", "değiştirmek istiyorum", "usta lazım", "yapan var mı", "yapan varmı",
                "yardımcı olabilecek", "nereden yaptırabilirim", "kime yaptırabilirim", "önerisi olan"]
BRANS_KELIME = ["personel takip", "mesai", "takip sistemi", "kartlı geçiş", "makine", "pres", "enjeksiyon", "ekstruder", "dolum", "paketleme", "ambalaj", "etiketleme", "boyahane", "ram makinesi",
                "sağım", "yem", "dozaj", "karıştırıcı", "puantaj", "giriş çıkış", "parmak izi", "otopark", "garaj", "showroom",
                "perdah", "erp", "muhasebe", "barkod", "crm", "chatbot", "termostat", "inverter", "güneş paneli", "wincc", "tia portal", "oee", "uzaktan izleme", "tank seviye", "pompa", "arıtma", "duruş", "üretim takip",
                "sayaç", "sıcaklık takip", "analizör", "modbus", "profinet", "konveyör", "makine", "cnc", "hmi", "scada", "röle", "tartım", "kantar", "yazılım", "program", "uygulama",
                "yapay zeka", "stok", "envanter", "fiber", "internet", "modem", "sunucu", "kabinet", "iot", "villa", "sera",
                "sığınak", "havalandırma", "ısıtma", "kümes", "elektronik", "kart tasarım", "gömülü", "arduino", "prototip",
                "enerji izleme", "cctv", "pdks", "kablo tavası", "elektrik", "usta", "sigorta", "priz", "kablo", "tesisat", "aydınlatma", "avize", "led", "kamera", "alarm",
                "güneş", "panel", "ges", "inverter", "epoksi", "zemin", "silim", "pano", "trifaze", "otomasyon", "plc",
                "kapı motoru", "turnike", "kartlı", "akıllı ev", "arıza", "kaçak akım", "şalter", "jeneratör", "uydu", "network"]
IHTIYAC_KELIME = TALEP_KELIME + ["elektrik", "usta", "arıza", "kamera", "panel", "tesisat", "zemin", "sigorta", "aydınlatma"]
# Kurumsal / resmi / ihale / is ilani -> elenir
HARIC = ["ihale", "ilan.gov.tr", "ekap", "kik.gov", "resmi gazete", "belediye", "valilik", "müdürlüğü", "bakanlığı",
         ".gov.tr", ".bel.tr", "açık artırma", "icra", "a.ş.", "ltd. şti", "ltd.şti", "san. ve tic", "osb",
         "kariyer.net", "indeed", "linkedin.com/jobs", "eleman alınacak", "personel alımı", "iş ilanı", "maaş",
         "hizmetinizdeyiz", "firmamız", "7/24 hizmet", "kurumsal"]

durum_kilit = threading.Lock()
olaylar = []          # canli akis
ajan_durum = {}       # ajan id -> {durum, sorgu, sayac}
bulunanlar = []
istatistik = {"tarama": 0, "bulunan": 0, "incelenen": 0, "baslangic": time.time()}
calisiyor = {"aktif": True}


def oku_json(f, v):
    try:
        with open(f, "r", encoding="utf-8") as h:
            return json.load(h)
    except Exception:
        return v


def yaz_json(f, d):
    tmp = f + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(d, h, ensure_ascii=False, indent=1)
    os.replace(tmp, f)


AYAR = oku_json(AYAR_F, None)
if not AYAR:
    AYAR = dict(VARSAYILAN_AYAR)
    yaz_json(AYAR_F, AYAR)
for k, v in VARSAYILAN_AYAR.items():
    AYAR.setdefault(k, v)
bulunanlar = oku_json(BULUNAN_F, [])
istatistik["bulunan"] = len(bulunanlar)


def olay(ajan, tip, metin):
    with durum_kilit:
        olaylar.append({"t": time.time(), "ajan": ajan, "tip": tip, "metin": metin})
        del olaylar[:-300]


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
        "Accept-Language": "tr-TR,tr;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def temizle(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def kaynak_google_haber(q):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:%dd" % max(1, int(AYAR["sadece_son_gun"])), "hl": "tr", "gl": "TR", "ceid": "TR:tr"})
    out = []
    for it in ET.fromstring(http_get(url)).iter("item"):
        out.append({"baslik": temizle(it.findtext("title")), "link": it.findtext("link") or "",
                    "ozet": temizle(it.findtext("description"))[:300], "kaynak": "Google Haberler",
                    "tarih": it.findtext("pubDate") or ""})
    return out


_bing_kilit = threading.Lock()
_yerel = threading.local()
_bing_son = [0.0]


def kaynak_bing(q):
    with _bing_kilit:  # tum ajanlar icin en fazla ~1 istek / 2.5 sn
        bekle = 2.5 - (time.time() - _bing_son[0])
        if bekle > 0:
            time.sleep(bekle)
        _bing_son[0] = time.time()
    aid = getattr(_yerel, "ajan", None)
    if aid and aid in ajan_durum:
        ajan_durum[aid]["durum"] = "TARIYOR"
        ajan_durum[aid]["t"] = time.time()
    url = "https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "format": "rss", "setlang": "tr", "cc": "TR", "qft": '+filterui:age-lt%d' % (1440 * max(1, int(AYAR.get("web_gun", 7))))})
    out = []
    for it in ET.fromstring(http_get(url)).iter("item"):
        out.append({"baslik": temizle(it.findtext("title")), "link": it.findtext("link") or "",
                    "ozet": temizle(it.findtext("description"))[:300], "kaynak": "Bing",
                    "tarih": it.findtext("pubDate") or ""})
    return out


def kaynak_ddg(q):
    h = http_get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q, "kl": "tr-tr", "df": "d" if int(AYAR["sadece_son_gun"]) <= 1 else "w"}))
    out = []
    for m in re.finditer(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', h, re.S):
        link = m.group(1)
        if "uddg=" in link:
            link = urllib.parse.unquote(link.split("uddg=")[1].split("&")[0])
        out.append({"baslik": temizle(m.group(2)), "link": link, "ozet": temizle(m.group(3))[:300],
                    "kaynak": "DuckDuckGo", "tarih": ""})
    return out


# ---- Ek arama motorlari (genel ayristirici: dis baglantilar + yanindaki metin) ----
_motor_kilit = {}
_motor_son = {}


def _motor_bekle(ad, aralik=2.5):
    kl = _motor_kilit.setdefault(ad, threading.Lock())
    with kl:
        b = aralik - (time.time() - _motor_son.get(ad, 0))
        if b > 0:
            time.sleep(b)
        _motor_son[ad] = time.time()
    aid = getattr(_yerel, "ajan", None)
    if aid and aid in ajan_durum:
        ajan_durum[aid]["durum"] = "TARIYOR"
        ajan_durum[aid]["t"] = time.time()


def _genel_ayristir(h, motor, haric_alan):
    out, gorulen = [], set()
    for m in re.finditer(r'<a\b[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', h, re.S):
        link, baslik = html.unescape(m.group(1)), temizle(m.group(2))
        if "RU=" in link:  # yahoo yonlendirme
            link = urllib.parse.unquote(link.split("RU=")[1].split("/R")[0])
        if len(baslik) < 18 or any(d in link for d in haric_alan) or link in gorulen:
            continue
        gorulen.add(link)
        ozet = temizle(h[m.end(): m.end() + 1200])[:300]
        out.append({"baslik": baslik[:200], "link": link, "ozet": ozet, "kaynak": motor, "tarih": ""})
        if len(out) >= 15:
            break
    return out


def kaynak_yahoo(q):
    _motor_bekle("Yahoo")
    h = http_get("https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": q, "vl": "lang_tr", "btf": "w"}))
    return _genel_ayristir(h, "Yahoo", ["yahoo.com", "yimg.com", "bing.com/aclick"])


def kaynak_brave(q):
    _motor_bekle("Brave", 4)
    h = http_get("https://search.brave.com/search?" + urllib.parse.urlencode({"q": q, "tf": "pw", "country": "tr"}))
    return _genel_ayristir(h, "Brave", ["brave.com", "imgs.search"])


def kaynak_mojeek(q):
    _motor_bekle("Mojeek", 3)
    h = http_get("https://www.mojeek.com/search?" + urllib.parse.urlencode({"q": q, "lb": "tr"}))
    return _genel_ayristir(h, "Mojeek", ["mojeek.com"])


def kaynak_ddg_lite(q):
    _motor_bekle("DuckDuckGo", 4)
    h = http_get("https://lite.duckduckgo.com/lite/?" + urllib.parse.urlencode({"q": q, "kl": "tr-tr", "df": "w"}))
    return _genel_ayristir(h, "DuckDuckGo", ["duckduckgo.com"])


KAYNAKLAR = [("Bing", kaynak_bing), ("Yahoo", kaynak_yahoo), ("Brave", kaynak_brave), ("Mojeek", kaynak_mojeek), ("DuckDuckGo", kaynak_ddg_lite)]
# Kaynak sagligi: ust uste 4 hata -> 30 dk dinlendir
kaynak_saglik = {ad: {"hata": 0, "kapali_kadar": 0, "basari": 0} for ad, _ in KAYNAKLAR}


def kaynak_sec(adet=2):
    acik = [k for k in KAYNAKLAR if time.time() >= kaynak_saglik[k[0]]["kapali_kadar"]]
    return random.sample(acik, min(adet, len(acik))) if acik else KAYNAKLAR[:1]


def kaynak_sonuc(ad, basarili):
    ks = kaynak_saglik[ad]
    if basarili:
        ks["hata"] = 0; ks["basari"] += 1
    else:
        ks["hata"] += 1
        if ks["hata"] >= 4:
            ks["kapali_kadar"] = time.time() + 1800; ks["hata"] = 0
            olay("SISTEM", "bilgi", "%s şu an engelliyor, 30 dk dinlendiriliyor" % ad)


from email.utils import parsedate_to_datetime
import datetime


def taze_mi(s):
    """Tarihi belli olanlarda sadece son X gun; tarihi olmayanlar (zaten tarih filtreli aramadan gelir) kabul."""
    if not s.get("tarih"):
        return True
    try:
        t = parsedate_to_datetime(s["tarih"])
        s["tarih_iso"] = t.timestamp()
        return (time.time() - t.timestamp()) <= int(AYAR.get("web_gun", 7)) * 86400 + 3600
    except Exception:
        return True


# SATICI / REKLAM ilanlari (biz musteri ariyoruz, satici degil)
SATICI_KELIME = ["satılık", "satıyorum", "satışta", "satış", "toptan", "perakende", "stokta", "stoklarla", "stok sınırlı",
                 "kampanya", "indirim", "fırsat", "uygun fiyat", "uygun fiyatlı", "kargo", "ücretsiz kargo", "sıfır ürün",
                 "ikinci el", "2. el", "bayilik", "distribütör", "hizmetinizdeyiz", "hizmet veriyoruz", "hizmet vermekteyiz",
                 "firmamız", "ekibimiz", "yapılır", "yapılmaktadır", "montajı yapılır", "garantili",
                 "dm atın", "dm'den", "bilgi için", "detaylı bilgi için", "www."]
FIYAT_RE = re.compile(r"\d[\d.,]*\s*(?:tl|₺|lira|try)\b|(?:tl|₺)\s*\d", re.I)


# ---- ANLAM KURALLARI: "arıyorum" bir HIZMET/USTA icin mi? ----
RED_KELIME = ["kiralık", "kiraya", "kiralamak", "satılık", "emlak", "daire", "arsa", "tarla", "hobi bahçesi", "bağ evi kiralık",
              "araba", "otomobil", "araç arıyorum", "iş arıyorum", "işe girmek", "iş bakıyorum", "çalışacak yer", "cv",
              "maaş", "sgk", "eleman arıyoruz", "personel arıyoruz", "kayıp", "kedi", "köpek", "ev arıyorum", "oda arıyorum",
              "ev arkadaşı", "ikinci el", "takas", "hediye", "kampanya", "kurs arıyorum", "öğrenmek istiyorum"]
_HIZMETCI = r"(sistem|sistemi|program|programı|cihaz|cihazı|marka|elektrikçi|elektrik ustası|elektrik ustasi|ustası|usta|firma|firması|şirket|programcı|yazılımcı|teknisyen|tamirci|montajcı|uzman|ekip|servis|biri|birini|kişi|yapan|kuran|bilen)"
_ISTEK = r"(arıyorum|arıyoruz|lazım|gerekli|gerekiyor|tavsiye|önerebilir|önerir|önerisi|var mı|varmı|bulabilir)"
HIZMET_RE = [
    re.compile(_HIZMETCI + r"[^.!?\n]{0,25}?" + _ISTEK),
    re.compile(r"(yaptırmak|yaptırmayı|kurdurmak|kurdurmayı|taktırmak|çektirmek|değiştirmek|değiştirtmek|tamir ettirmek|yazdırmak|döşetmek|kaplatmak|bakım yaptırmak)[^.!?\n]{0,20}?(istiyorum|istiyoruz|düşünüyorum|lazım|gerek)"),
    re.compile(r"(kim yapar|kim kurar|kim yapıyor|nereye yaptırabilirim|nereden yaptırabilirim|kime yaptırabilirim|yapan var mı|yapan varmı|bilen var mı|bilen varmı|fiyat alabilir|teklif istiyorum|teklif almak istiyorum)"),
    re.compile(r"(atıyor|çalışmıyor|bozuldu|yandı|arıza yaptı|arızalandı|kesiliyor|durdu)[^.!?\n]{0,40}?(usta|elektrikçi|yardım|ne yapmalı|ne yapabilirim|lazım|bakabilecek)"),
]


def tr_kucuk(metin):
    return (metin or "").replace("İ", "i").replace("I", "ı").lower()


# Is arayan USTA / kendini tanitan hizmet veren (rakip) - musteri degil
USTA_RE = re.compile(r"(\biş[iı]? (arıyorum|arıyoruz|bakıyorum|bakıyoruz)|\biş(ler)?inizi|\d+\s*(yıllık|senelik)\s*(usta|ustay|elektrik|tecrübe|deneyim)|"
                     r"ustayım|elektrikçiyim|teknisyenim|teknikerim|mühendisim|ustasıyım|tecrübeliyim|deneyimliyim|müsaitim|boştayım|"
                     r"götürü|yevmiye|yövmiye|yomiye|günlük haftalık|haftalık|çalışırım|iş verin|iş verebilecek|işiniz varsa|"
                     r"işi olan|iş olursa|ekibimle|ekip olarak|ekibimizle|bize ulaşın|bizi arayın|arayabilirsiniz|ulaşabilirsiniz|"
                     r"hizmet vermekteyim|hizmet veriyorum|yapıyorum|yapmaktayım|yaparım|yapılır)")


def usta_mi(metin):
    m = USTA_RE.search(tr_kucuk(metin))
    return m.group(0) if m else ""


def hizmet_talebi_mi(metin):
    m = tr_kucuk(metin)
    if any(k in m for k in RED_KELIME) or usta_mi(m):
        return False
    return any(rx.search(m) for rx in HIZMET_RE)


def satici_mi(metin):
    return bool(satici_neden(metin))


def satici_neden(metin):
    m = tr_kucuk(metin)
    f = FIYAT_RE.search(m)
    if f:
        return "fiyat var (" + f.group(0) + ")"
    for k in SATICI_KELIME:
        if k in m:
            return "satıcı ifadesi (" + k + ")"
    return ""


# Facebook/X/WhatsApp ekranindaki dugme yazilari (ilanin parcasi degil)
ARAYUZ_YAZI = re.compile(r"\b(takip et|takiptesin|katıl|beğen|yorum yap|paylaş|yanıtla|tümünü gör|devamını gör|daha fazla gör|"
                         r"çeviriyi gör|sponsorlu|önerilen gönderi|yorumlar|yorum|paylaşım|görüntüleme|reels|repost|follow|like|reply)\b", re.I)


def arayuz_temizle(metin):
    m = re.sub(r"(\b(\w+)\b)(\s+\2\b){2,}", " ", metin or "", flags=re.I)  # "Facebook Facebook Facebook" gibi gizli tekrarlar
    return re.sub(r"\s+", " ", ARAYUZ_YAZI.sub(" ", m)).strip()


from collections import deque
incelemeler = deque(maxlen=3000)
elenme_sayac = {}


# ===================== TITANTEK YAPAY ZEKA CEKIRDEGI =====================
# Binlerce ornek ilanla egitilmis model (musteri talebi / usta / satis / emlak / haber / sohbet).
# Internet ve ucret gerektirmez; YOKSAY ve GERI AL ile kendini egitmeye devam eder.
_MODEL = None
MODEL_EK_F = os.path.join(BASE, "zeka_cekirdek_ogrenme.json")
_model_ek = None


def _model():
    global _MODEL, _model_ek
    if _MODEL is None:
        try:
            import arayuz
            _MODEL = json.loads(arayuz.MODEL)
        except Exception:
            _MODEL = {"b": 0, "w": {}}
        _model_ek = oku_json(MODEL_EK_F, {})
    return _MODEL


def _ozellik(metin):
    t = re.sub(r"\d", "0", tr_kucuk(metin))
    f = set()
    w = re.findall(r"(?u)\b\w\w+\b", t)
    f.update("w:" + x for x in w)
    f.update("w:" + a + " " + b for a, b in zip(w, w[1:]))
    for k in re.sub(r"\s+", " ", t).split():
        k = " " + k + " "
        for n in range(3, 6):
            for i in range(0, max(1, len(k) - n + 1)):
                f.add("c:" + k[i:i + n])
                if len(k) < n:
                    break
    return f


def model_olasilik(metin):
    import math
    M = _model()
    f = _ozellik(metin)
    z = M["b"] + sum(M["w"].get(x, 0) + _model_ek.get(x, 0) for x in f)
    z = max(-30, min(30, z))
    return 1 / (1 + math.exp(-z))


def model_ogret(metin, musteri):
    """Kullanici geri bildirimiyle (YOKSAY / GERI AL) cevrimici ogrenme."""
    _model()
    p = model_olasilik(metin)
    hata = (1.0 if musteri else 0.0) - p
    for x in _ozellik(metin):
        _model_ek[x] = round(_model_ek.get(x, 0) + 0.12 * hata, 4)
    try:
        yaz_json(MODEL_EK_F, _model_ek)
    except Exception:
        pass


def karar_ver(metin):
    kabul, neden = _kural_karar(metin)
    try:
        p = model_olasilik(arayuz_temizle(metin))
    except Exception:
        return kabul, neden
    sert = neden.startswith(("konu dışı", "kurumsal", "fiyat", "satıcı", "iş arayan"))
    if kabul and p < 0.35:
        return False, "yapay zekâ: müşteri talebi değil (%%%d)" % int(p * 100)
    if not kabul and not sert and p >= 0.9 and any(k in tr_kucuk(metin) for k in BRANS_KELIME):
        return True, "yapay zekâ: müşteri talebi (%%%d)" % int(p * 100)
    return kabul, neden


def _kural_karar(metin):
    """(kabul, neden) - her ilanin neden kabul/elendigini aciklar."""
    m = tr_kucuk(arayuz_temizle(metin))
    for k in RED_KELIME:
        if k in m:
            return False, "konu dışı (" + k + ")"
    for h in HARIC:
        if h in m:
            return False, "kurumsal/resmi (" + h + ")"
    sn = satici_neden(m)
    if sn:
        return False, sn
    us = usta_mi(m)
    if us:
        return False, "iş arayan usta / hizmet veren (" + us + ")"
    if not any(t in m for t in TALEP_KELIME):
        return False, "talep cümlesi yok (arıyorum/lazım/yaptırmak...)"
    if not hizmet_talebi_mi(m):
        return False, "hizmet talebi değil"
    if not any(k in m for k in BRANS_KELIME):
        return False, "bizim branşla ilgisi yok"
    return True, "müşteri talebi"


def inceleme_kaydet(kaynak, ajan_ad, baslik, link, kabul, neden):
    incelemeler.append({"t": time.time(), "kaynak": kaynak, "ajan": ajan_ad, "baslik": (baslik or "")[:220],
                        "link": link or "", "kabul": kabul, "neden": neden})
    anahtar = neden.split(" (")[0]
    elenme_sayac[anahtar] = elenme_sayac.get(anahtar, 0) + 1


def ankara_mi(metin):
    m = metin.lower()
    return any(k in m for k in ["ankara", "kahramankazan", "kazan", "saray", "sincan", "etimesgut", "yenimahalle", "keçiören",
                                "çankaya", "pursaklar", "mamak", "gölbaşı", "altındağ", "polatlı", "temelli", "ostim", "ivedik"])


def puanla(sonuc):
    metin = tr_kucuk(sonuc["baslik"] + " " + sonuc["ozet"] + " " + sonuc.get("link", ""))
    kabul, neden = karar_ver(metin)
    sonuc["_neden"] = neden
    if not kabul:
        return -1
    p = 0
    for b in AYAR["bolge"]:
        if b.lower() in metin:
            p += 3 if b.lower() != "ankara" else 1
    for k in IHTIYAC_KELIME:
        if k in metin:
            p += 1
    return p


def telefona_gonder(baslik, metin, link):
    kanal = AYAR.get("telefon_bildirim_kanali")
    if not kanal:
        return
    try:
        req = urllib.request.Request("https://ntfy.sh/" + urllib.parse.quote(kanal), data=metin.encode("utf-8"),
                                     headers={"Title": baslik.encode("utf-8").decode("latin-1", "ignore") or "TITANTEK",
                                              "Click": link, "Tags": "rotating_light", "Priority": "high"})
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:
        olay("SISTEM", "hata", "Telefon bildirimi gitmedi: %s" % e)


gorulen = set()
SILINEN_F = os.path.join(BASE, "silinenler.json")
silinenler = set(oku_json(SILINEN_F, []))


def kaydet_bulunan(ajan, s, puan):
    anahtar = hashlib.md5((s["link"] or s["baslik"]).encode()).hexdigest()
    with durum_kilit:
        if anahtar in gorulen or anahtar in silinenler or any(x["id"] == anahtar for x in bulunanlar):
            return False
        gorulen.add(anahtar)
    tel, mail, kim = iletisim_getir(s)
    if (tel or mail):
        yz = claude_karar(s["baslik"] + "\n" + s["ozet"])
        if yz is not None and not yz.get("talep"):
            olay(ajan["id"], "bilgi", "Yapay zekâ eledi: " + s["baslik"][:60])
            return False
    if not tel and not mail:
        olay(ajan["id"], "tarama", "İletişim yok, atlandı: " + s["baslik"][:60])
        return False
    with durum_kilit:
        kayit = dict(s, id=anahtar, ajan=ajan["id"], ajan_ad=ajan["ad"], puan=puan, firma=kim, telefon=tel, eposta=mail,
                     ankara=ankara_mi(s["baslik"] + " " + s["ozet"] + " " + s.get("link", "")),
                     bulundu=time.strftime("%d.%m.%Y %H:%M"), okundu=False)
        zeka_degerlendir(kayit)
        bulunanlar.insert(0, kayit)
        del bulunanlar[2000:]
        istatistik["bulunan"] = len(bulunanlar)
        yaz_json(BULUNAN_F, bulunanlar)
    if kayit.get("zeka_yoksaydi"):
        olay(ajan["id"], "bilgi", "Zekâ yoksaydı (önceki tercihlerine benziyor): " + s["baslik"][:60])
        return True
    olay(ajan["id"], "bulundu", s["baslik"])
    olay(ajan["id"], "iletisim", json.dumps({"id": anahtar, "firma": kim, "telefon": tel, "eposta": mail, "baslik": s["baslik"],
                                             "ozet": s["ozet"], "ankara": kayit["ankara"], "ajan_ad": ajan["ad"], "zeka": kayit.get("zeka")}, ensure_ascii=False))
    ek = ("\nKisi: " + kim if kim else "") + ("\nTel: " + ", ".join(tel) if tel else "") + ("\nMail: " + ", ".join(mail) if mail else "")
    threading.Thread(target=telefona_gonder, daemon=True,
                     args=("[" + ajan["ad"] + "] Yeni musteri", s["baslik"] + ek, s["link"])).start()
    return True


TEL_RE = re.compile(r"(?:\+?90[\s\-.]?)?\(?0?\s?([2-5]\d{2})\)?[\s\-.]?(\d{3})[\s\-.]?(\d{2})[\s\-.]?(\d{2})(?!\d)")
MAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.(?:com|net|org|gov|edu|bel|av|k12)(?:\.tr)?\b|[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.tr\b")


def iletisim_cikar(metin):
    tel, mail = [], []
    for m in TEL_RE.finditer(metin):
        t = "0%s %s %s %s" % m.groups()
        if t not in tel and not t.startswith("0444"):
            tel.append(t)
    for m in MAIL_RE.finditer(metin):
        e = m.group(0).lower()
        if e not in mail and not e.endswith((".png", ".jpg")) and "example" not in e and "sentry" not in e:
            mail.append(e)
    return tel[:3], mail[:3]


def iletisim_getir(s):
    """Ilan metni + ilan sayfasindan telefon/e-posta. Sayfanin alt bilgisindeki site telefonlarini almamak icin
    once ilan metnine, sonra sayfanin icerik kismina bakar."""
    tel, mail = iletisim_cikar(s["baslik"] + " " + s["ozet"])
    kim = ""
    if (not tel and not mail) and s.get("link"):
        try:
            sayfa = http_get(s["link"], timeout=20)
            sayfa = re.sub(r"<(script|style|footer|header|nav)[^>]*>.*?</\1>", " ", sayfa, flags=re.S | re.I)
            duz = temizle(sayfa)
            # ilanla ilgili kisim: talep kelimesinin gectigi yerin cevresi
            parcalar = [duz[max(0, m.start() - 600): m.end() + 900] for m in re.finditer("|".join(map(re.escape, TALEP_KELIME)), duz.lower())][:5]
            tel, mail = iletisim_cikar(" ".join(parcalar))
        except Exception:
            pass
    m = re.search(r"(?:Ad Soyad|İsim|Adı|Yetkili)\s*[:\-]\s*([A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?: [A-ZÇĞİÖŞÜ][a-zçğıöşü]+)?)", s["baslik"] + " " + s["ozet"])
    if m:
        kim = m.group(1)
    return tel, mail, kim


DIS_AJAN = {"FACEBOOK": "Facebook Grup Gözcüsü", "INSTAGRAM": "Instagram Gözcüsü", "WHATSAPP": "WhatsApp Grup Gözcüsü", "X": "X (Twitter) Gözcüsü", "LINKEDIN": "LinkedIn Gözcüsü"}


WA_GONDEREN = re.compile(r"^\[[^\]]*\]\s*([^:]{2,40}):")


def disaridan_kaydet(kaynak, metin, link, grup, yazar="", profil=""):
    """Tarayici eklentisinden gelen paylasim/mesaj. Sadece talep + iletisim varsa kaydedilir."""
    kaynak = kaynak.upper()
    ajan = {"id": kaynak, "ad": DIS_AJAN.get(kaynak, kaynak)}
    duz = arayuz_temizle(re.sub(r"\s+", " ", metin or "").strip())
    kucuk = tr_kucuk(duz)
    istatistik["incelenen"] += 1
    kabul, neden = karar_ver(duz)
    if not kabul:
        inceleme_kaydet(DIS_AJAN.get(kaynak, kaynak), grup or "", duz[:220], link, False, neden)
        return False
    tel, mail = iletisim_cikar(duz)
    kim = (yazar or "").strip()
    if kaynak == "WHATSAPP" and not kim:
        m = WA_GONDEREN.match(duz)
        if m:
            kim = m.group(1).strip()
    if kim and re.sub(r"\D", "", kim).__len__() >= 10:   # gonderen kayitli degilse WhatsApp numarasini gosterir
        t, _ = iletisim_cikar(kim)
        tel = tel or t
        kim = ""
    if not tel and not mail and not (kim and (kaynak == "WHATSAPP" or profil)):
        inceleme_kaydet(DIS_AJAN.get(kaynak, kaynak), grup or "", duz[:220], link, False, "iletişim bilgisi yok")
        return False
    inceleme_kaydet(DIS_AJAN.get(kaynak, kaynak), grup or "", duz[:220], link, True, "MÜŞTERİ ✔")
    anahtar = hashlib.md5((kaynak + duz[:200]).encode()).hexdigest()
    with durum_kilit:
        if anahtar in silinenler or any(x["id"] == anahtar for x in bulunanlar):
            return False
    yz = claude_karar(duz)
    if yz is not None and not yz.get("talep"):
        olay(kaynak, "bilgi", "Yapay zekâ eledi (müşteri talebi değil): " + duz[:60])
        return False
    with durum_kilit:
        kayit = {"id": anahtar, "baslik": (grup + ": " if grup else "") + duz[:110], "ozet": duz[:400], "link": link or "",
                 "kaynak": DIS_AJAN.get(kaynak, kaynak), "tarih": "", "tarih_iso": time.time(), "ajan": kaynak,
                 "ajan_ad": ajan["ad"], "puan": 9, "firma": kim, "profil": profil or "", "telefon": tel, "eposta": mail, "ankara": ankara_mi(duz + " " + (grup or "")),
                 "bulundu": time.strftime("%d.%m.%Y %H:%M"), "okundu": False}
        if yz:
            kayit["yz"] = yz
        zeka_degerlendir(kayit)
        bulunanlar.insert(0, kayit)
        istatistik["bulunan"] = len(bulunanlar)
        yaz_json(BULUNAN_F, bulunanlar)
    if kayit.get("zeka_yoksaydi"):
        olay(kaynak, "bilgi", "Zekâ yoksaydı (önceki tercihlerine benziyor): " + kayit["baslik"][:60])
        return True
    if kaynak in ajan_durum:
        ajan_durum[kaynak]["bulunan"] += 1
    olay(kaynak, "bulundu", kayit["baslik"])
    olay(kaynak, "iletisim", json.dumps({"id": anahtar, "firma": kim, "profil": profil or "", "kanal": kaynak, "telefon": tel, "eposta": mail, "baslik": kayit["baslik"],
                                         "ozet": duz[:400], "ankara": kayit["ankara"], "ajan_ad": ajan["ad"], "zeka": kayit.get("zeka")}, ensure_ascii=False))
    threading.Thread(target=telefona_gonder, daemon=True,
                     args=("[" + ajan["ad"] + "] Yeni musteri", duz[:250] + ("\nKisi: " + kim if kim else "") + ("\nTel: " + ", ".join(tel) if tel else "") + ("\nProfil: " + profil if profil else ""), link or "https://web.whatsapp.com")).start()
    return True


# ---- Grup bulucu: katilinacak WhatsApp / Facebook gruplarini bulur (katilmayi kullanici yapar) ----
GRUP_F = os.path.join(BASE, "gruplar.json")
gruplar = oku_json(GRUP_F, [])
GRUP_SORGU = ['"chat.whatsapp.com" otomasyon', '"chat.whatsapp.com" PLC', '"chat.whatsapp.com" elektrik elektronik',
              '"chat.whatsapp.com" epoksi zemin', '"chat.whatsapp.com" sanayiciler', '"chat.whatsapp.com" fabrika',
              '"chat.whatsapp.com" yazılım', '"chat.whatsapp.com" insan kaynakları', '"chat.whatsapp.com" Ankara esnaf',
              'otomasyon PLC whatsapp grubu', 'PLC SCADA whatsapp grubu katıl', 'elektrik otomasyon facebook grubu',
              'site:facebook.com/groups otomasyon PLC', 'site:facebook.com/groups SCADA', 'site:facebook.com/groups epoksi zemin',
              'site:facebook.com/groups zemin kaplama ustaları', 'site:facebook.com/groups yazılım iş ilanları freelance',
              'site:facebook.com/groups insan kaynakları uzmanları', 'site:facebook.com/groups fabrika sahipleri',
              'site:facebook.com/groups sanayiciler', 'site:facebook.com/groups OSB', 'site:facebook.com/groups akıllı ev',
              'site:facebook.com/groups Ankara usta arıyorum', 'site:facebook.com/groups Kahramankazan',
              'site:facebook.com/groups elektrikçiler', 'site:facebook.com/groups güneş enerjisi GES']
WA_RE = re.compile(r"https?://chat\.whatsapp\.com/(?:invite/)?[A-Za-z0-9]{18,30}")
FB_RE = re.compile(r"https?://(?:www\.|m\.)?facebook\.com/groups/[A-Za-z0-9._\-]+")


def grup_ekle(tur, link, ad):
    link = link.rstrip("/")
    with durum_kilit:
        if any(g["link"] == link for g in gruplar):
            return
        gruplar.insert(0, {"tur": tur, "link": link, "ad": ad[:90], "bulundu": time.strftime("%d.%m.%Y %H:%M"), "katildim": False})
        yaz_json(GRUP_F, gruplar)
    olay("GRUP", "bilgi", "Yeni %s grubu bulundu: %s" % (tur, ad[:60]))


def siradaki_grup():
    bugun = time.strftime("%d.%m.%Y")
    with durum_kilit:
        bugun_sayi = sum(1 for g in gruplar if g.get("deneme", "").startswith(bugun))
        if not AYAR.get("otomatik_katil") or not calisiyor["aktif"] or bugun_sayi >= int(AYAR.get("gunluk_katilma_limiti", 3)):
            return None
        for g in reversed(gruplar):
            if not g.get("katildim") and not g.get("deneme"):
                g["deneme"] = time.strftime("%d.%m.%Y %H:%M")
                yaz_json(GRUP_F, gruplar)
                olay("GRUP", "bilgi", "Gruba katılma deneniyor: " + g["ad"][:60])
                return dict(g)
    return None


def grup_sonuc(link, sonuc):
    with durum_kilit:
        for g in gruplar:
            if g["link"] == link:
                g["katildim"] = sonuc == "katildi"
                g["sonuc"] = sonuc
        yaz_json(GRUP_F, gruplar)
    olay("GRUP", "bulundu" if sonuc == "katildi" else "bilgi",
         {"katildi": "Gruba katılındı", "onay_bekliyor": "Katılma isteği gönderildi (yönetici onayı bekliyor)",
          "basarisiz": "Gruba katılınamadı (link geçersiz olabilir)"}.get(sonuc, sonuc) + ": " + link[-40:])


def grup_bulucu():
    ajan_durum["GRUP"] = {"durum": "HAZIRLANIYOR", "sorgu": "", "kaynak": "", "sayac": 0, "bulunan": 0}
    time.sleep(20)
    while True:
        for q in GRUP_SORGU:
            for kad, kfn in KAYNAKLAR:
                if not calisiyor["aktif"]:
                    time.sleep(5)
                    continue
                _yerel.ajan = "GRUP"
                ajan_durum["GRUP"].update(durum="SIRADA", sorgu=q, kaynak=kad)
                olay("GRUP", "tarama", "%s → %s" % (kad, q))
                try:
                    for s in kfn(q)[:15]:
                        metin = s["link"] + " " + s["baslik"] + " " + s["ozet"]
                        for m in WA_RE.findall(metin):
                            grup_ekle("WhatsApp", m, s["baslik"])
                        for m in FB_RE.findall(metin):
                            grup_ekle("Facebook", m, s["baslik"])
                        if "whatsapp" in s["baslik"].lower() and s["link"] and "chat.whatsapp.com" not in s["link"]:
                            try:
                                for m in set(WA_RE.findall(http_get(s["link"], timeout=15))):
                                    grup_ekle("WhatsApp", m, s["baslik"])
                            except Exception:
                                pass
                except Exception as e:
                    olay("GRUP", "hata", "%s ulaşılamadı (%s)" % (kad, type(e).__name__))
                ajan_durum["GRUP"]["sayac"] += 1
                ajan_durum["GRUP"]["bulunan"] = len(gruplar)
                time.sleep(random.uniform(5, 10))
        ajan_durum["GRUP"].update(durum="DİNLENİYOR", sorgu="Sonraki tur: 6 saat")
        time.sleep(6 * 3600)


# ---- ARAMA ROTASI: konu "tirnak icinde" + talep kaliplari; sehir sadece ek kelime ----
_FIIL = r"\b(yaptırmak|yaptırmayı|kurdurmak|taktırmak|çektirmek|değiştirmek|yazdırmak|istiyorum|istiyoruz|arıyorum|arıyoruz|arıyor|lazım|acil|" \
        r"tavsiye|eder|misiniz|kim|yapar|kurar|bilen|var|mı|fiyat|teklifi|almak|önerebilir|önerisi|öneri|nasıl|yapılır|için|bir|usta|ustası|aranıyor)\b"
TALEP_OR = '(arıyorum OR lazım OR "yaptırmak istiyorum" OR "kurdurmak istiyorum" OR tavsiye OR "kim yapar" OR "bilen var mı" OR "önerebilir misiniz")'
HARIC_SITE = "-site:wikipedia.org -site:tr.wikipedia.org -site:youtube.com/watch -site:tripadvisor.com.tr -site:sahibinden.com/satilik"


def sorgu_yap(sablon, bolge):
    siteler = re.findall(r"site:\S+", sablon)
    govde = re.sub(r"site:\S+|\{b\}|\"", " ", sablon)
    konu = re.sub(r"\s+", " ", re.sub(_FIIL, " ", tr_kucuk(govde))).strip()
    konu = " ".join(konu.split()[:2])  # 2 kelime: Bing tam eslesmede cok daralmasin
    if not konu:
        return sablon.replace("{b}", bolge).strip()
    b = "" if bolge in ("Türkiye", "") else bolge
    return " ".join(x for x in [" ".join(siteler), '"%s"' % konu, TALEP_OR, b, "" if siteler else HARIC_SITE] if x)


# ---- KURUMSAL FIRSAT ISLEME ----
KURUMSAL_F = os.path.join(BASE, "kurumsal.json")
kurumsal = oku_json(KURUMSAL_F, [])
_kurumsal_kuyruk = []
_BUYUK = r"[A-ZÇĞİÖŞÜ0-9][\wÇĞİÖŞÜçğıöşü&.'\-]*"
_EK = (r"(?:A\.?Ş\.?|AŞ|Ltd\.?\s?Şti\.?|LTD\.?\s?ŞTİ\.?|Limited|Anonim|San\.?\s?(?:ve\s)?Tic\.?(?:\s(?:A\.?Ş\.?|Ltd\.?\s?Şti\.?))?|"
       r"Sanayi|Holding|Grup|Group|Makina|Makine|Fabrikası|Teknoloji|Otomotiv|Tekstil|Gıda|Plastik|Metal|Mobilya|Enerji|İnşaat|Lojistik|Kimya|Elektrik|Elektronik)")
FIRMA_RE = re.compile(r"((?:" + _BUYUK + r"\s){1,4}" + _EK + r")")
DIZIN_ALAN = ["kariyer.net", "indeed.", "linkedin.", "secretcv", "yenibiris", "facebook.", "instagram.", "youtube.", "wikipedia", "x.com", "twitter.",
              "sikayetvar", "glassdoor", "eleman.net", "isinolsun", "bing.com", "yahoo.", "google."]


def firma_adi_bul(baslik, ozet=""):
    b = re.sub(r"\s*[|–-]\s*(Kariyer\.net|Indeed.*|LinkedIn|SecretCV|Yenibiris.*)\s*$", "", baslik, flags=re.I)
    m = re.match(r"(.+?)\s+(?:hiring|işe alım yapıyor)\s", b, re.I)
    if m:
        return m.group(1).strip()
    parca = [x.strip() for x in re.split(r"\s[-–|]\s", b) if x.strip()]
    for x in parca[1:] + parca[:1]:
        m = FIRMA_RE.search(x + " ")
        if m:
            return m.group(1).strip(" -|")
    m = FIRMA_RE.search(ozet or "")
    if m:
        return m.group(1).strip(" -|")
    if len(parca) >= 2 and len(parca[1]) > 3 and not re.search(r"ankara|istanbul|izmir|bursa|türkiye|konya|kocaeli|merkez", parca[1], re.I):
        return parca[1][:70]
    return ""


def firma_iletisim(firma):
    """Firma adindan web/telefon/e-posta bulur (Bing + firma sitesi)."""
    tel, mail, web = [], [], ""
    try:
        _yerel.ajan = None
        for s in kaynak_bing('"%s" iletişim' % firma)[:6]:
            alan = urllib.parse.urlparse(s["link"]).netloc.lower()
            if not alan or any(d in alan for d in DIZIN_ALAN):
                continue
            t, m = iletisim_cikar(s["baslik"] + " " + s["ozet"])
            tel += [x for x in t if x not in tel]; mail += [x for x in m if x not in mail]
            if not web:
                web = "https://" + alan
                try:
                    sayfa = temizle(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", http_get(s["link"], timeout=15), flags=re.S | re.I))
                    t, m = iletisim_cikar(sayfa)
                    tel += [x for x in t if x not in tel]; mail += [x for x in m if x not in mail]
                except Exception:
                    pass
            if tel and mail:
                break
    except Exception:
        pass
    return tel[:3], mail[:3], web


def kurumsal_eposta(f):
    konu = "%s için %s — TİTANTEK" % (f["firma"], f["hizmet"].split(" —")[0].split(":")[0])
    govde = ("Merhaba,\n\n%s ile ilgili %s gördük. TİTANTEK olarak Ankara merkezli; endüstriyel otomasyon (PLC/SCADA), elektrik tesisatı ve pano, "
             "PDKS/kartlı geçiş, kamera, GES ve özel yazılım alanlarında hizmet veriyoruz.\n\nSize özel önerimiz: %s.\n\n"
             "Uygun olursanız tesisinizde ücretsiz keşif yapıp net bir teklif sunmak isteriz.\n\nSaygılarımızla,\nTİTANTEK\n"
             "+90 530 340 50 96 · info@titantekyapi.com.tr · titantekyapi.com.tr") % (
        f["firma"], {"İş ilanı": "yayınladığınız ilanı", "Yatırım": "yeni yatırım haberinizi", "OSB firması": "firmanızı", "Doğrudan talep": "paylaştığınız teklif/tedarikçi talebini"}.get(f["sinyal"], "firmanızı"), f["hizmet"])
    return konu, govde


IS_SITESI = ["kariyer.net", "indeed.com", "linkedin.com/jobs", "secretcv.com", "yenibiris.com", "eleman.net", "isinolsun.com", "glassdoor.com"]
# Bizimle AYNI isi yapan firmalar (rakip / tedarikci) - musteri degil
RAKIP_KELIME = ["güvenlik", "kamera", "cctv", "elektrik", "otomasyon", "elektronik", "enerji", "solar", "güneş", "ges ", "yazılım", "bilişim",
                "bilgisayar", "network", "telekom", "iletişim sistem", "mühendislik", "taahhüt", "epoksi", "zemin", "pano", "aydınlatma",
                "akıllı ev", "pdks", "turnike", "bariyer", "alarm", "teknik servis", "kablo", "led", "teknoloji"]
SAYFA_KELIME = ["rehber", "platform", "firmalar", "kurumlar", "kuruluşlar", "liste", "dizin", "katalog", "firma bul", "sektörel",
                "tıkla", "portal", "bilgi bankası", "sayfası", "üyeler", "üye firmalar", "anasayfa", "ana sayfa", "home", "hakkımızda", "iletişim", "ürünler", "kategori", "haberler", "giriş", "kayıt", "sepet",
                "kampanya", "taksit", "alışveriş", "indirim", "fiyatları", "ilanları", "ilanlar", "iş ilanı", "iş ilanları"]
TICARET_KELIME = ["sepete ekle", "alışverişe başla", "kargo", "taksit", "fiyatları", "satın al", "kampanya", "₺", " tl"]


def kurumsal_red(ajan, s, firma):
    """Kurumsal sonucun neden musteri olmadigini dondurur ('' = uygun)."""
    link, metin = s.get("link", "").lower(), tr_kucuk(s["baslik"] + " " + s.get("ozet", ""))
    if ajan["sinyal"] == "İş ilanı" and not any(d in link for d in IS_SITESI):
        return "iş ilanı sitesi değil"
    if ajan["sinyal"] == "Doğrudan talep":
        if any(h in link + " " + metin for h in ["ekap", "ilan.gov.tr", ".gov.tr", ".bel.tr", "belediye", "valilik", "bakanlığı", "kik.gov", "ihalesi", "ihale ilanı"]):
            return "resmi ihale / kamu"
        if not re.search(r"teklif|tedarikçi|firma arıyor|çözüm ortağı|hizmet alımı|satın alma|ihtiyacımız|arıyoruz|talep", metin):
            return "talep ifadesi yok"
        if satici_mi(metin) or usta_mi(metin):
            return "satıcı / hizmet veren ilanı"
    if ajan["sinyal"] == "Yatırım" and not re.search(r"fabrika|tesis|yatırım|temel|üretim|kapasite|osb|açılış|inşaat", metin):
        return "yatırım haberi değil"
    if any(k in metin for k in TICARET_KELIME) and ajan["sinyal"] != "İş ilanı":
        return "satış / e-ticaret sitesi"
    fk = tr_kucuk(firma)
    if any(k in fk for k in SAYFA_KELIME) or len(re.sub(r"\W", "", fk)) < 4:
        return "firma adı değil (" + firma[:30] + ")"
    # OSB / yatirim: gercek sirket unvani (A.S., Ltd., San. Tic., Makina, Gida...) sart
    if ajan["sinyal"] in ("OSB firması", "Yatırım") and not FIRMA_RE.search(firma + " "):
        return "şirket unvanı yok (" + firma[:30] + ")"
    for k in RAKIP_KELIME:
        if k.strip() in fk:
            return "rakip / aynı işi yapan firma (" + k.strip() + ")"
    return ""


def kurumsal_isle(ajan, s):
    firma = firma_adi_bul(s["baslik"], s.get("ozet", ""))
    if not firma and ajan["sinyal"] == "Doğrudan talep":
        alan = urllib.parse.urlparse(s.get("link", "")).netloc.lower().replace("www.", "")
        if alan and not any(d in alan for d in DIZIN_ALAN + ["linkedin.", "facebook."]):
            firma = alan.split(".")[0].upper()
        elif "linkedin.com/posts/" in s.get("link", ""):
            firma = s["link"].split("/posts/")[1].split("_")[0].replace("-", " ").title()
    neden = kurumsal_red(ajan, s, firma or "")
    if firma and neden:
        inceleme_kaydet(s.get("kaynak", ""), ajan["ad"], s["baslik"], s["link"], False, neden)
        return False
    if not firma or len(firma) < 3:
        inceleme_kaydet(s.get("kaynak", ""), ajan["ad"], s["baslik"], s["link"], False, "firma adı çıkarılamadı")
        return False
    anahtar = hashlib.md5(tr_kucuk(re.sub(r"\W+", "", firma)).encode()).hexdigest()[:16]
    with durum_kilit:
        mevcut = next((x for x in kurumsal if x["id"] == anahtar), None)
        if mevcut:
            if ajan["hizmet"] not in mevcut["hizmetler"]:
                mevcut["hizmetler"].append(ajan["hizmet"]); mevcut["sinyaller"].append(s["baslik"][:140])
                yaz_json(KURUMSAL_F, kurumsal)
            return False
        f = {"id": anahtar, "firma": firma, "sinyal": ajan["sinyal"], "hizmet": ajan["hizmet"], "hizmetler": [ajan["hizmet"]],
             "sinyaller": [s["baslik"][:140]], "link": s["link"], "ankara": ankara_mi(s["baslik"] + " " + s.get("ozet", "")),
             "tel": [], "mail": [], "web": "", "bulundu": time.strftime("%d.%m.%Y %H:%M"), "t": time.time(), "durum": "yeni"}
        kurumsal.insert(0, f)
        del kurumsal[3000:]
        yaz_json(KURUMSAL_F, kurumsal)
        _kurumsal_kuyruk.append(anahtar)
    inceleme_kaydet(s.get("kaynak", ""), ajan["ad"], s["baslik"], s["link"], True, "KURUMSAL FIRSAT ✔ " + firma)
    olay(ajan["id"], "bulundu", "🏢 Kurumsal fırsat: %s — %s" % (firma, ajan["hizmet"]))
    return True


def kurumsal_iletisim_dongu():
    while True:
        time.sleep(8)
        if not _kurumsal_kuyruk or not calisiyor["aktif"]:
            continue
        anahtar = _kurumsal_kuyruk.pop(0)
        f = next((x for x in kurumsal if x["id"] == anahtar), None)
        if not f:
            continue
        tel, mail, web = firma_iletisim(f["firma"])
        with durum_kilit:
            f.update(tel=tel, mail=mail, web=web)
            f["eposta_konu"], f["eposta"] = kurumsal_eposta(f)
            yaz_json(KURUMSAL_F, kurumsal)
        if tel or mail:
            olay("SISTEM", "iletisim", json.dumps({"firma": f["firma"], "telefon": tel, "eposta": mail, "baslik": "Kurumsal: " + f["firma"]}, ensure_ascii=False))
            threading.Thread(target=telefona_gonder, daemon=True, args=("[Kurumsal firsat] " + f["firma"],
                             f["hizmet"] + ("\nTel: " + ", ".join(tel) if tel else "") + ("\nMail: " + ", ".join(mail) if mail else ""), web or f["link"])).start()


def ajan_dongu(ajan, gecikme):
    time.sleep(gecikme)
    while True:
        if not calisiyor["aktif"]:
            ajan_durum[ajan["id"]].update(durum="BEKLEMEDE", sorgu="")
            time.sleep(2)
            continue
        # TUM TURKIYE: Ankara sadece oncelik (listede ustte). Her turda Ankara + Turkiye geneli + 2 farkli sehir
        diger = [c for c in TURKIYE if c not in ("Ankara", "Türkiye")]
        tur_bolge = ["Ankara", random.choice(["Türkiye"] + diger)]
        for sablon in ajan["sorgular"]:
            for b in tur_bolge if "{b}" in sablon else [""]:
                q = sablon.replace("{b}", b if b != "Türkiye" else "").strip() if ajan.get("kurumsal") else sorgu_yap(sablon, b)
                for kad, kfn in (KAYNAKLAR[:1] if ajan.get("kurumsal") else kaynak_sec(2)):
                    if not calisiyor["aktif"]:
                        break
                    _yerel.ajan = ajan["id"]
                    ajan_durum[ajan["id"]].update(durum="SIRADA", sorgu=q, kaynak=kad)
                    olay(ajan["id"], "tarama", "🔎 %s'de ARANIYOR: \"%s\"" % (kad, q))
                    try:
                        sonuclar = kfn(q)
                        kaynak_sonuc(kad, True)
                    except Exception as e:
                        olay(ajan["id"], "hata", "%s ulaşılamadı (%s)" % (kad, type(e).__name__))
                        kaynak_sonuc(kad, False)
                        sonuclar = []
                    istatistik["tarama"] += 1
                    ajan_durum[ajan["id"]]["sayac"] += 1
                    istatistik["incelenen"] += len(sonuclar[:15])
                    ajan_durum[ajan["id"]]["son"] = [x["baslik"][:80] for x in sonuclar[:3]]
                    ajan_durum[ajan["id"]]["inc"] = ajan_durum[ajan["id"]].get("inc", 0) + len(sonuclar[:15])
                    uygun = 0
                    if ajan.get("kurumsal"):
                        for s in sonuclar[:15]:
                            if kurumsal_isle(ajan, s):
                                ajan_durum[ajan["id"]]["bulunan"] += 1
                                uygun += 1
                        if sonuclar:
                            olay(ajan["id"], "tur", "   ↳ %d sonuç → %d yeni kurumsal fırsat" % (len(sonuclar[:15]), uygun))
                        ajan_durum[ajan["id"]]["durum"] = "SIRADA"
                        time.sleep(random.uniform(3, 8))
                        continue
                    for s in sonuclar[:15]:
                        if not taze_mi(s):
                            inceleme_kaydet(kad, ajan["ad"], s["baslik"], s["link"], False, "eski tarihli")
                            continue
                        p = puanla(s)
                        if p < 0:
                            inceleme_kaydet(kad, ajan["ad"], s["baslik"], s["link"], False, s.get("_neden", "elendi"))
                        elif p < 3:
                            inceleme_kaydet(kad, ajan["ad"], s["baslik"], s["link"], False, "puan düşük")
                        elif kaydet_bulunan(ajan, s, p):
                            inceleme_kaydet(kad, ajan["ad"], s["baslik"], s["link"], True, "MÜŞTERİ ✔")
                            ajan_durum[ajan["id"]]["bulunan"] += 1
                            uygun += 1
                        else:
                            inceleme_kaydet(kad, ajan["ad"], s["baslik"], s["link"], False, "iletişim bilgisi yok / daha önce görüldü")
                    if sonuclar:
                        olay(ajan["id"], "tur", "   ↳ %d sonuç incelendi → %s" % (len(sonuclar[:15]),
                             ("%d MÜŞTERİ bulundu" % uygun) if uygun else "müşteri talebi yok (reklam/haber/eski ilan)"))
                    ajan_durum[ajan["id"]]["durum"] = "SIRADA"
                    time.sleep(random.uniform(3, 8))
        ajan_durum[ajan["id"]].update(durum="DİNLENİYOR", sorgu="Sonraki tur: %d dk" % AYAR["tarama_araligi_dakika"])
        olay(ajan["id"], "tur", "Tur tamamlandı")
        time.sleep(AYAR["tarama_araligi_dakika"] * 60)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def gonder(self, kod, veri, tip="application/json; charset=utf-8"):
        if isinstance(veri, (dict, list)):
            veri = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", tip)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(veri)

    def uzaktan_mi(self):
        return bool(self.headers.get("Cf-Connecting-Ip") or self.headers.get("Cf-Ray")) or self.client_address[0] not in ("127.0.0.1", "::1")

    def yetkili_mi(self):
        if not self.uzaktan_mi():
            return True
        c = self.headers.get("Cookie", "")
        return ("tt_oturum=" + _oturum_anahtari()) in c

    def giris_sayfasi(self, hata=""):
        sayfa = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TITANTEK Ajan Merkezi</title><style>body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 50% 40%,#2a0408,#050304 70%);
font-family:Segoe UI,Arial;color:#eee}form{background:rgba(20,4,8,.9);border:1px solid #ff1f2d;border-radius:10px;padding:30px;width:300px;box-shadow:0 0 40px rgba(255,31,45,.3);text-align:center}
h1{margin:0 0 6px;font-size:22px;letter-spacing:4px;background:linear-gradient(90deg,#ddd,#ff7a1a);-webkit-background-clip:text;color:transparent}
p{color:#a88;font-size:12px;margin:0 0 18px;letter-spacing:2px}input{width:100%;box-sizing:border-box;padding:12px;border-radius:6px;border:1px solid #4a1016;background:#000;color:#fff;font-size:18px;text-align:center;letter-spacing:6px}
button{margin-top:14px;width:100%;padding:12px;border:0;border-radius:6px;background:#ff1f2d;color:#000;font-weight:900;letter-spacing:2px;cursor:pointer}.h{color:#ff6b6b;font-size:12px;margin-top:10px}</style></head>
<body><form method="post" action="/giris"><h1>TİTANTEK</h1><p>AJAN MERKEZİ · UZAKTAN ERİŞİM</p><input name="sifre" type="password" inputmode="numeric" placeholder="ŞİFRE" autofocus>
<button>GİRİŞ</button><div class="h">{HATA}</div></form></body></html>""".replace("{HATA}", hata)
        self.gonder(200, sayfa.encode("utf-8"), "text/html; charset=utf-8")

    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if not self.yetkili_mi():
            return self.giris_sayfasi()
        if p.path == "/api/durum":
            for k, t0 in list(son_sinyal.items()):
                if time.time() - t0 > 30:
                    ajan_durum[k].update(durum="BEKLEMEDE", sorgu="Tarayıcıda sayfa açılınca izler")
            son = float(urllib.parse.parse_qs(p.query).get("son", ["0"])[0])
            with durum_kilit:
                yeni = [o for o in olaylar if o["t"] > son]
                return self.gonder(200, {"ajanlar": [dict(a, **ajan_durum[a["id"]]) for a in TUM_AJANLAR],
                                         "olaylar": yeni, "istatistik": istatistik, "aktif": calisiyor["aktif"],
                                         "bulunan_sayi": len(bulunanlar), "surum": SURUM, "sunucu": SUNUCU, "kurumsal_sayi": sum(1 for f in kurumsal if f.get("durum") == "yeni"), "uzak": dict(uzak, sifre=AYAR.get("uzak_sifre") if not self.uzaktan_mi() else "", kanal=AYAR.get("link_kanali") if not self.uzaktan_mi() else ""), "zeka_ogrenme": {"n_iyi": zeka_model["n_iyi"], "n_kotu": zeka_model["n_kotu"]},
                                         "kaynaklar": {k: {"basari": v["basari"], "acik": time.time() >= v["kapali_kadar"]} for k, v in kaynak_saglik.items()}, "okunmamis": sum(1 for x in bulunanlar if not x["okundu"] and not x.get("yoksay")),
                                         "ayar": dict(AYAR, claude_api_anahtari=("••••" + AYAR.get("claude_api_anahtari", "")[-4:]) if AYAR.get("claude_api_anahtari") else "")})
        if p.path == "/api/katil_sirasi":
            return self.gonder(200, siradaki_grup() or {})
        if p.path == "/api/incelemeler":
            return self.gonder(200, {"liste": list(incelemeler)[-1500:][::-1], "sayac": elenme_sayac})
        if p.path in ("/sonuclar", "/sonuclar.html"):
            import arayuz
            return self.gonder(200, getattr(arayuz, "SONUCLAR", "<h1>Sayfa yok</h1>").encode("utf-8"), "text/html; charset=utf-8")
        if p.path == "/api/disa_aktar":
            tur = urllib.parse.parse_qs(p.query).get("tur", ["musteri"])[0]
            veri_csv = disa_aktar_csv(tur)
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="TITANTEK_%s_%s.csv"' % (tur, time.strftime("%Y%m%d")))
            self.end_headers()
            self.wfile.write(veri_csv)
            return
        if p.path == "/api/kurumsal":
            with durum_kilit:
                return self.gonder(200, kurumsal[:800])
        if p.path == "/api/sohbet_durum":
            h, c = ollama_hazir()
            return self.gonder(200, dict(sohbet_durum, yerel_hazir=h, ollama_calisiyor=c, claude=bool(AYAR.get("claude_api_anahtari")), model=sohbet_modeli()))
        if p.path == "/api/tb/ekran":
            png = uzak_komut("ekran", s=urllib.parse.parse_qs(p.query).get("s", ["whatsapp"])[0])
            if not png:
                return self.gonder(503, b"", "image/jpeg")
            return self.gonder(200, png, "image/jpeg")
        if p.path == "/api/gruplar":
            with durum_kilit:
                return self.gonder(200, gruplar)
        if p.path == "/api/bulunanlar":
            with durum_kilit:
                return self.gonder(200, bulunanlar[:500])
        if p.path in ("/terminal", "/terminal.html"):
            import arayuz
            return self.gonder(200, getattr(arayuz, "TERMINAL", "<h1>Terminal yok</h1>").encode("utf-8"), "text/html; charset=utf-8")
        dosya = "index.html" if p.path in ("/", "", "/index.html") else os.path.basename(p.path)
        if dosya == "index.html":
            # Arayuz programin ICINDE gomulu (exe'de klasor aramaya gerek yok)
            for aday in (os.path.join(WEB, "index.html"), os.path.join(BASE, "web", "index.html")):
                if os.path.isfile(aday) and "--gelistirme" in sys.argv:
                    with open(aday, "rb") as h:
                        return self.gonder(200, h.read(), "text/html; charset=utf-8")
            import arayuz
            return self.gonder(200, arayuz.HTML.encode("utf-8"), "text/html; charset=utf-8")
        for klasor in (WEB, os.path.join(BASE, "web"), BASE):
            yol = os.path.join(klasor, dosya)
            if os.path.isfile(yol):
                break
        else:
            return self.gonder(404, b"yok", "text/plain")
        tip = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css",
               ".png": "image/png", ".jpg": "image/jpeg", ".mp3": "audio/mpeg"}.get(os.path.splitext(yol)[1].lower(), "application/octet-stream")
        with open(yol, "rb") as h:
            self.gonder(200, h.read(), tip)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, GET")
        self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        govde = self.rfile.read(n) or b"{}"
        if self.path == "/giris":
            sifre = urllib.parse.parse_qs(govde.decode("utf-8", "ignore")).get("sifre", [""])[0].strip()
            if sifre and sifre == str(AYAR.get("uzak_sifre")):
                self.send_response(303)
                self.send_header("Set-Cookie", "tt_oturum=%s; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Lax" % _oturum_anahtari())
                self.send_header("Location", "/")
                self.end_headers()
                olay("SISTEM", "bilgi", "Uzaktan giriş yapıldı (%s)" % self.headers.get("Cf-Connecting-Ip", "?"))
                return
            time.sleep(1.5)
            return self.giris_sayfasi("Şifre yanlış")
        if not self.yetkili_mi():
            return self.gonder(401, {"hata": "giriş gerekli"})
        veri = json.loads(govde)
        if self.path == "/api/nabiz":
            k = veri.get("kaynak", "").upper()
            if k in ajan_durum:
                ajan_durum[k].update(durum="TARIYOR", sorgu=veri.get("grup", "") or "Sayfa izleniyor", kaynak="Eklenti")
                ajan_durum[k]["sayac"] += int(veri.get("adet", 0))
                son_sinyal[k] = time.time()
            return self.gonder(200, {"ok": True})
        if self.path == "/api/disaridan":
            ok = disaridan_kaydet(veri.get("kaynak", ""), veri.get("metin", ""), veri.get("link", ""), veri.get("grup", ""), veri.get("yazar", ""), veri.get("profil", ""))
            return self.gonder(200, {"ok": True, "kaydedildi": ok})
        elif self.path == "/api/grup_katildim":
            grup_sonuc(veri.get("link", ""), veri.get("sonuc", "katildi"))
        elif self.path == "/api/kontrol":
            calisiyor["aktif"] = bool(veri.get("aktif", True))
            olay("SISTEM", "bilgi", "Sistem " + ("BAŞLATILDI" if calisiyor["aktif"] else "DURDURULDU"))
        elif self.path == "/api/okundu":
            with durum_kilit:
                for x in bulunanlar:
                    if veri.get("id") in (None, x["id"]):
                        x["okundu"] = True
                yaz_json(BULUNAN_F, bulunanlar)
        elif self.path == "/api/yoksay":
            with durum_kilit:
                for x in bulunanlar:
                    if x["id"] == veri.get("id"):
                        x["yoksay"] = bool(veri.get("deger", True))
                        x["okundu"] = True
                        zeka_ogren(x, kotu=x["yoksay"])
                        model_ogret(x.get("baslik", "") + " " + x.get("ozet", ""), musteri=not x["yoksay"])
                yaz_json(BULUNAN_F, bulunanlar)
        elif self.path == "/api/kurumsal_durum":
            with durum_kilit:
                for f in kurumsal:
                    if f["id"] == veri.get("id"):
                        f["durum"] = veri.get("durum", "yeni")
                        f["durum_t"] = time.time()
                        f.pop("hatirlatildi", None)
                yaz_json(KURUMSAL_F, kurumsal)
        elif self.path == "/api/sohbet":
            try:
                cevap = sohbet_cevap(veri.get("gecmis", []))
            except Exception as e:
                return self.gonder(200, {"cevap": "Bir hata oldu: %s" % str(e)[:100], "motor": sohbet_durum["motor"]})
            if cevap is None:
                return self.gonder(200, {"kurulum_gerekli": True, "durum": sohbet_durum})
            if "[[DURDUR]]" in cevap:
                calisiyor["aktif"] = False; olay("SISTEM", "bilgi", "Sohbetten: tarama DURDURULDU")
            if "[[BASLAT]]" in cevap:
                calisiyor["aktif"] = True; olay("SISTEM", "bilgi", "Sohbetten: tarama BAŞLATILDI")
            return self.gonder(200, {"cevap": cevap.replace("[[DURDUR]]", "").replace("[[BASLAT]]", "").strip(), "motor": sohbet_durum["motor"]})
        elif self.path == "/api/sohbet_kur":
            if not sohbet_durum["kurulum"] or sohbet_durum["kurulum"].startswith(("hata", "kurulamadı")):
                sohbet_durum["kurulum"] = "başlıyor"
                threading.Thread(target=ollama_kur, daemon=True).start()
        elif self.path == "/api/tb/islem":
            uzak_komut(veri.get("tip", ""), **{k: v for k, v in veri.items() if k != "tip"})
        elif self.path == "/api/sil":
            with durum_kilit:
                silinen = [x for x in bulunanlar if x["id"] == veri.get("id")]
                bulunanlar[:] = [x for x in bulunanlar if x["id"] != veri.get("id")]
                yaz_json(BULUNAN_F, bulunanlar)
                silinenler.add(veri.get("id"))
                yaz_json(SILINEN_F, list(silinenler)[-5000:])
            for x in silinen:   # silmek = "bu tarz ilan istemiyorum" -> yapay zeka ogrenir
                zeka_ogren(x, kotu=True)
                model_ogret(x.get("baslik", "") + " " + x.get("ozet", ""), musteri=False)
            if silinen:
                olay("SISTEM", "bilgi", "Silindi ve öğrenildi: benzer ilanlar artık daha az gösterilecek")
        elif self.path == "/api/ayar":
            for k in ("bolge", "telefon_bildirim_kanali", "tarama_araligi_dakika", "sadece_son_gun", "ses", "otomatik_katil", "gunluk_katilma_limiti", "claude_api_anahtari", "uzak_sifre"):
                if k in veri:
                    AYAR[k] = veri[k]
            yaz_json(AYAR_F, AYAR)
            olay("SISTEM", "bilgi", "Ayarlar kaydedildi")
        elif self.path == "/api/test_bildirim":
            threading.Thread(target=telefona_gonder, daemon=True,
                             args=("TITANTEK Ajan Merkezi", "Test bildirimi - telefon baglantisi calisiyor.", "https://titantekyapi.com.tr")).start()
        self.gonder(200, {"ok": True})


def pencere_ac(url):
    """Edge/Chrome uygulama modunda (adres cubugu olmadan) ac."""
    la = os.environ.get("LOCALAPPDATA", "")
    adaylar = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",           # ONCE CHROME (WhatsApp/Facebook orada acik)
               r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               os.path.join(la, r"Google\Chrome\Application\chrome.exe") if la else "",
               shutil.which("chrome") or "",
               r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
               shutil.which("msedge") or "", shutil.which("chromium") or ""]
    for a in adaylar:
        if a and os.path.isfile(a):
            try:
                subprocess.Popen([a, "--app=" + url, "--window-size=1600,950"])
                return
            except Exception:
                pass
    webbrowser.open(url)


# ===================== KENDI TARAYICISI (eklenti gerekmez) =====================
# Program kendi Chrome penceresini acar (ayri profil: C:\TITANTEK\tarayici_profili).
# Ilk seferde WhatsApp QR okutulur ve Facebook'a giris yapilir; sonra hep hatirlar.
# Okur, gruplara gunde sinirli katilir. MESAJ YAZMAZ.
def gozcu_tarayici():
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        olay("SISTEM", "hata", "Tarayıcı modülü yok — WhatsApp/Facebook izleme kapalı")
        return
    import arayuz
    profil = os.path.join(BASE, "tarayici_profili")
    katil_sayfalari = {}
    sonraki_katilma = [time.time() + 180]

    def mesaj(kaynak_bilgi, ham):
        try:
            m = json.loads(ham)
        except Exception:
            return None
        yol, veri = m.get("yol"), m.get("veri") or {}
        sayfa = kaynak_bilgi.get("page")
        if yol == "disaridan":
            disaridan_kaydet(veri.get("kaynak", ""), veri.get("metin", ""), veri.get("link", ""), veri.get("grup", ""), veri.get("yazar", ""), veri.get("profil", ""))
        elif yol == "nabiz":
            k = str(veri.get("kaynak", "")).upper()
            if k in ajan_durum:
                ajan_durum[k].update(durum="TARIYOR", sorgu=veri.get("grup", "") or "Sayfa izleniyor", kaynak="Tarayıcı")
                ajan_durum[k]["sayac"] += int(veri.get("adet", 0) or 0)
                son_sinyal[k] = time.time()
        elif yol == "grup_link":
            grup_ekle(veri.get("tur", "Facebook"), veri.get("link", ""), veri.get("ad", "") or veri.get("link", ""))
        elif yol == "ben_katilma_sekmesi_miyim":
            g = katil_sayfalari.get(id(sayfa))
            return json.dumps(g[1]) if g else ""
        elif yol == "katilma_sonucu":
            g = katil_sayfalari.pop(id(sayfa), None)
            if g:
                grup_sonuc(g[1]["link"], m.get("sonuc", "basarisiz"))
                try:
                    g[0].close()
                except Exception:
                    pass
        return ""

    if "--guncelleme-sonrasi" in sys.argv:
        time.sleep(3)
    ctx = None
    hata = None
    for deneme in range(4):
        if deneme:
            eski_tarayicilari_kapat(profil)
            time.sleep(4)
        for kanal in ("chrome", "msedge", None):
            try:
                pw = sync_playwright().start()
                if SUNUCU:
                    ctx = pw.chromium.launch_persistent_context(
                        profil, headless=True, viewport={"width": 1280, "height": 800}, locale="tr-TR",
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
                        args=["--disable-blink-features=AutomationControlled", "--no-sandbox"], ignore_default_args=["--enable-automation"])
                else:
                    ctx = pw.chromium.launch_persistent_context(
                        profil, channel=kanal, headless=False, no_viewport=True,
                        args=["--start-maximized", "--disable-blink-features=AutomationControlled"],
                        ignore_default_args=["--enable-automation"])
                break
            except Exception as e:
                try:
                    pw.stop()
                except Exception:
                    pass
                ctx = None
                hata = e
        if ctx:
            break
    if not ctx:
        olay("SISTEM", "hata", "Chrome açılamadı: %s" % str(hata)[:80])
        return
    ctx.expose_binding("titantekGonder", mesaj)
    if os.environ.get("TT_TEST_HTML"):  # yalnizca gelistirme testi
        ctx.route("https://web.whatsapp.com/**", lambda r: r.fulfill(body=open(os.environ["TT_TEST_HTML"], encoding="utf-8").read(), content_type="text/html"))
        ctx.route("https://www.facebook.com/**", lambda r: r.fulfill(body=open(os.environ.get("TT_TEST_FB", os.environ["TT_TEST_HTML"]), encoding="utf-8").read(), content_type="text/html; charset=utf-8"))
    ctx.add_init_script(arayuz.GOZCU_JS)
    sayfalar = ctx.pages
    wa = sayfalar[0] if sayfalar else ctx.new_page()
    wa.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
    fb = ctx.new_page()
    try:
        fb.goto("https://www.facebook.com/groups/feed/", wait_until="domcontentloaded")
    except Exception:
        pass
    for isaret, adres in (("x_acildi", "https://x.com/login"), ("li_acildi", "https://www.linkedin.com/login")):
        if not os.path.exists(os.path.join(profil, isaret)):
            try:
                ctx.new_page().goto(adres, wait_until="domcontentloaded")
                open(os.path.join(profil, isaret), "w").close()
            except Exception:
                pass
    wa.bring_to_front()
    uzak_sayfa["whatsapp"], uzak_sayfa["facebook"] = wa, fb
    for p_ in ctx.pages:
        if "x.com" in p_.url:
            uzak_sayfa["x"] = p_
        elif "linkedin" in p_.url:
            uzak_sayfa["linkedin"] = p_
    olay("SISTEM", "bilgi", "WhatsApp/Facebook penceresi açıldı (ilk seferde QR okutup giriş yapın)" +
         (" — sunucuda: 📱 BAĞLANTILAR düğmesinden" if SUNUCU else ""))
    fb_kaydir = 0
    GRUP_ARA = ["otomasyon", "PLC", "SCADA", "elektrik otomasyon", "epoksi zemin", "zemin kaplama", "elektrikçiler",
                "fabrika", "sanayiciler", "OSB", "insan kaynakları", "akıllı ev", "güneş enerjisi GES", "yazılım",
                "Ankara esnaf", "Kahramankazan", "Ankara usta", "inşaat şantiye", "mobilya atölyesi", "tekstil",
                "makine imalatı", "elektrik elektronik", "kamera güvenlik", "Ankara iş ilanları"]
    sonraki_grup_arama = [time.time() + (5 if os.environ.get("TT_TEST_HTML") else 600)]
    # Facebook GONDERI aramasi (en yeni gonderiler): musteri taleplerini dogrudan yakalar
    FB_TALEP_ARA = ["elektrikçi arıyorum", "acil elektrikçi lazım", "elektrik ustası arıyorum", "PLC programcı arıyorum",
                    "otomasyon firması arıyorum", "makine otomasyonu yaptırmak", "SCADA yaptırmak istiyorum",
                    "epoksi zemin yaptırmak istiyorum", "zemin kaplama yaptırmak istiyorum", "beton silim yaptırmak",
                    "personel takip sistemi önerisi", "PDKS önerisi", "kartlı geçiş sistemi tavsiye", "turnike sistemi lazım",
                    "kamera taktırmak istiyorum", "kamera sistemi kim kurar", "alarm sistemi tavsiye",
                    "akıllı ev sistemi yaptırmak", "güneş paneli kurdurmak istiyorum", "GES kurulum tavsiye",
                    "stok programı tavsiye", "program yazdırmak istiyorum", "yazılımcı arıyorum", "pano yaptırmak istiyorum",
                    "jeneratör arıza usta", "kaçak akım atıyor", "sigorta atıyor elektrikçi", "fiber internet çektirmek",
                    "konveyör yaptırmak", "makine revizyonu yaptırmak", "CNC elektrik arıza usta", "HMI ekran programlama",
                    "puantaj sistemi önerisi", "parmak izi cihazı tavsiye", "site girişi plaka tanıma", "bariyer sistemi tavsiye",
                    "garaj zemin epoksi", "otopark epoksi kaplama", "depo zemin kaplama", "villa otomasyonu yaptırmak",
                    "sera otomasyonu", "kümes otomasyonu", "inverter arızası", "güneş paneli bakım", "web sitesi yaptırmak istiyorum",
                    "mobil uygulama yaptırmak", "barkod sistemi tavsiye", "elektrik panosu yaptırmak", "aydınlatma montajı usta",
                    "fabrikamız için otomasyon firması arıyoruz", "tedarikçi arıyoruz elektrik", "teklif vermek isteyen firmalar otomasyon",
                    "çözüm ortağı arıyoruz otomasyon", "firmamız için PDKS teklif", "fabrika çatı GES teklif almak istiyoruz",
                    "kamera sistemi için teklif bekliyoruz", "PLC revizyonu için firma arıyoruz", "epoksi zemin için teklif bekliyoruz"]
    FB_FILTRE = "eyJyZWNlbnRfcG9zdHM6MCI6IntcIm5hbWVcIjogXCJyZWNlbnRfcG9zdHNcIiwgXCJhcmdzXCI6IFwiXCJ9In0="
    sonraki_gonderi_arama = [time.time() + (8 if os.environ.get("TT_TEST_HTML") else 60)]
    gonderi_sira = [0]
    sonraki_x_arama = [time.time() + 150]
    sonraki_li_arama = [time.time() + 240]
    sonraki_grup_ici = [time.time() + 120]
    GRUP_ICI_KELIME = ["elektrikçi", "elektrik ustası", "kamera", "alarm", "PLC", "otomasyon", "epoksi", "zemin kaplama", "güneş paneli",
                       "akıllı ev", "pano", "sigorta atıyor", "kaçak akım", "PDKS", "personel takip", "turnike", "bariyer", "yazılım", "program"]
    while True:
        if tarayici_kapat.is_set():
            try:
                ctx.close()
                pw.stop()
            except Exception:
                pass
            tarayici_kapandi.set()
            return
        try:
            for _ in range(10):   # 5 sn; bu arada uzaktan goruntu/tiklama isteklerini isle
                uzak_komut_isle(ctx)
                wa.wait_for_timeout(500)
        except Exception:
            # pencere kapandiysa yeniden ac
            try:
                wa = ctx.new_page()
                wa.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
            except Exception:
                olay("SISTEM", "hata", "Tarayıcı penceresi kapandı — programı yeniden başlatın")
                return
        # Facebook akisini yavasca kaydir (yeni paylasimlar yuklensin)
        fb_kaydir += 1
        if fb_kaydir % 6 == 0:
            try:
                if fb_kaydir % 360 == 0:
                    fb.reload(wait_until="domcontentloaded")
                else:
                    fb.mouse.wheel(0, 900)
            except Exception:
                pass
        # Facebook'ta en yeni GONDERILERDE talep ara - 4 dakikada bir, konular sirayla
        if time.time() >= sonraki_gonderi_arama[0]:
            sonraki_gonderi_arama[0] = time.time() + 3 * 60
            konu = FB_TALEP_ARA[gonderi_sira[0] % len(FB_TALEP_ARA)]
            gonderi_sira[0] += 1
            try:
                ara = ctx.new_page()
                ara.goto("https://www.facebook.com/search/posts/?q=" + urllib.parse.quote(konu) + "&filters=" + FB_FILTRE,
                         wait_until="domcontentloaded")
                ajan_durum["FACEBOOK"].update(durum="TARIYOR", sorgu="Gönderi arama: " + konu, kaynak="Facebook")
                son_sinyal["FACEBOOK"] = time.time()
                olay("FACEBOOK", "tarama", "🔎 Facebook en yeni gönderilerde ARANIYOR: \"%s\"" % konu)
                for _ in range(6):
                    ara.wait_for_timeout(2500)
                    ara.mouse.wheel(0, 1600)
                ara.wait_for_timeout(3000)
                ara.close()
                wa.bring_to_front()
            except Exception:
                pass
        # KATILDIGIN Facebook gruplarinin ICINDE arama - 4 dakikada bir
        if time.time() >= sonraki_grup_ici[0]:
            sonraki_grup_ici[0] = time.time() + 4 * 60
            with durum_kilit:
                fbg = [g for g in gruplar if g.get("tur") == "Facebook" and g.get("katildim")]
            if fbg:
                g = random.choice(fbg)
                kelime = random.choice(GRUP_ICI_KELIME)
                try:
                    gp = ctx.new_page()
                    gp.goto(g["link"].rstrip("/") + "/search/?q=" + urllib.parse.quote(kelime), wait_until="domcontentloaded")
                    ajan_durum["FBGRUP"].update(durum="TARIYOR", sorgu="%s → %s" % (g["ad"][:25], kelime), kaynak="Facebook")
                    son_sinyal["FBGRUP"] = time.time()
                    olay("FBGRUP", "tarama", "🔎 Grup içinde ARANIYOR: \"%s\" — %s" % (kelime, g["ad"][:50]))
                    for _ in range(4):
                        gp.wait_for_timeout(2500)
                        gp.mouse.wheel(0, 1500)
                    gp.wait_for_timeout(2000)
                    gp.close()
                    wa.bring_to_front()
                except Exception:
                    pass
        # LinkedIn en yeni gonderiler - 15 dakikada bir (LinkedIn'e giris yapildiysa)
        if time.time() >= sonraki_li_arama[0]:
            sonraki_li_arama[0] = time.time() + 15 * 60
            konu = FB_TALEP_ARA[(gonderi_sira[0] * 5) % len(FB_TALEP_ARA)]
            try:
                lp = ctx.new_page()
                lp.goto("https://www.linkedin.com/search/results/content/?keywords=" + urllib.parse.quote(konu) + "&sortBy=%22date_posted%22",
                        wait_until="domcontentloaded")
                ajan_durum["LINKEDIN"].update(durum="TARIYOR", sorgu="Gönderi arama: " + konu, kaynak="LinkedIn")
                son_sinyal["LINKEDIN"] = time.time()
                olay("LINKEDIN", "tarama", "🔎 LinkedIn en yeni gönderilerde ARANIYOR: \"%s\"" % konu)
                for _ in range(4):
                    lp.wait_for_timeout(3000)
                    lp.mouse.wheel(0, 1400)
                lp.wait_for_timeout(2000)
                lp.close()
                wa.bring_to_front()
            except Exception:
                pass
        # X (Twitter) canli arama - 6 dakikada bir (X'e giris yapildiysa sonuc gelir)
        if time.time() >= sonraki_x_arama[0]:
            sonraki_x_arama[0] = time.time() + 6 * 60
            konu = FB_TALEP_ARA[(gonderi_sira[0] * 7) % len(FB_TALEP_ARA)]
            try:
                xs = ctx.new_page()
                xs.goto("https://x.com/search?q=" + urllib.parse.quote(konu + " lang:tr") + "&f=live", wait_until="domcontentloaded")
                ajan_durum["X"].update(durum="TARIYOR", sorgu="Canlı arama: " + konu, kaynak="X")
                son_sinyal["X"] = time.time()
                olay("X", "tarama", "🔎 X canlı akışında ARANIYOR: \"%s\"" % konu)
                for _ in range(5):
                    xs.wait_for_timeout(2500)
                    xs.mouse.wheel(0, 1500)
                xs.wait_for_timeout(2000)
                xs.close()
                wa.bring_to_front()
            except Exception:
                pass
        # Facebook'ta grup ara (sonuclari gozcu toplar) - 15 dakikada bir
        if time.time() >= sonraki_grup_arama[0]:
            sonraki_grup_arama[0] = time.time() + 15 * 60
            konu = random.choice(GRUP_ARA)
            try:
                ara = ctx.new_page()
                ara.goto("https://www.facebook.com/search/groups/?q=" + urllib.parse.quote(konu), wait_until="domcontentloaded")
                ajan_durum["GRUP"].update(durum="TARIYOR", sorgu="Facebook grup arama: " + konu, kaynak="Facebook")
                olay("GRUP", "tarama", "Facebook'ta grup aranıyor: " + konu)
                for _ in range(4):
                    ara.wait_for_timeout(3000)
                    ara.mouse.wheel(0, 1500)
                ara.wait_for_timeout(4000)
                ara.close()
                wa.bring_to_front()
            except Exception:
                pass
        # Gruba katilma (gunluk limitli)
        if time.time() >= sonraki_katilma[0]:
            sonraki_katilma[0] = time.time() + random.uniform(15, 30) * 60
            g = siradaki_grup()
            if g:
                url = g["link"]
                if g["tur"] == "WhatsApp":
                    url = "https://web.whatsapp.com/accept?code=" + url.rstrip("/").split("/")[-1]
                try:
                    yeni = ctx.new_page()
                    katil_sayfalari[id(yeni)] = (yeni, g)
                    yeni.goto(url, wait_until="domcontentloaded")
                    zaman = time.time() + 90
                    while id(yeni) in katil_sayfalari and time.time() < zaman:
                        wa.wait_for_timeout(2000)
                    if id(yeni) in katil_sayfalari:
                        katil_sayfalari.pop(id(yeni), None)
                        grup_sonuc(g["link"], "basarisiz")
                        yeni.close()
                    wa.bring_to_front()
                except Exception:
                    grup_sonuc(g["link"], "basarisiz")


TUM_AJANLAR = AJANLAR + [{"id": "GRUP", "ad": "Grup Bulucu", "renk": "#25d366"},
                         {"id": "WHATSAPP", "ad": "WhatsApp Gözcüsü", "renk": "#25d366"},
                         {"id": "FACEBOOK", "ad": "Facebook Gözcüsü", "renk": "#1877f2"},
                         {"id": "INSTAGRAM", "ad": "Instagram Gözcüsü", "renk": "#e1306c"},
                         {"id": "X", "ad": "X (Twitter) Gözcüsü", "renk": "#e7e9ea"},
                         {"id": "LINKEDIN", "ad": "LinkedIn Gözcüsü", "renk": "#0a66c2"},
                         {"id": "FBGRUP", "ad": "Grup İçi Arama", "renk": "#4267b2"}]
son_sinyal = {}


# ---- HIZLI GUNCELLEME: her 2 dakikada GitHub'i kontrol eder, yeni surum varsa hemen gecer ----
GUNCEL_DEPO = "https://raw.githubusercontent.com/azon222/titantek-ajan-guncelleme/main/"


tarayici_kapat = threading.Event()
tarayici_kapandi = threading.Event()


def yeni_surec_ortami():
    """PyInstaller tek-dosya exe'yi icinden yeniden baslatirken eski gecici klasoru kullanmasin (cokme sebebi)."""
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    for k in list(env):
        if k.startswith("_PYI") or k.startswith("_MEI"):
            env.pop(k, None)
    return env


def guvenli_yeniden_baslat():
    olay("SISTEM", "bilgi", "Yeni sürüme geçiliyor: tarayıcı kapatılıyor, program yeniden açılacak...")
    tarayici_kapat.set()
    tarayici_kapandi.wait(20)
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/f", "/im", "cloudflared.exe"], timeout=10, creationflags=0x08000000)
        except Exception:
            pass
    else:
        subprocess.run(["pkill", "-f", "cloudflared tunnel"], timeout=10)
        time.sleep(1)
        os._exit(3)  # systemd yeniden baslatir, baslat.py yeni surumu yukler
    time.sleep(1)
    try:
        flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        subprocess.Popen([sys.executable, "--guncelleme-sonrasi"], cwd=BASE, env=yeni_surec_ortami(),
                         creationflags=flags, close_fds=True)
    except Exception as e:
        olay("SISTEM", "hata", "Yeniden başlatılamadı: %s" % e)
        return
    os._exit(0)


# ---- Sunucuda gorunmez tarayiciyi uzaktan gorme/kullanma (QR okutma, giris) ----
uzak_sayfa = {}
_uzak_kuyruk = []


def uzak_komut(tip, **k):
    olay_ = threading.Event()
    kayit = {"tip": tip, "k": k, "ev": olay_, "sonuc": None}
    _uzak_kuyruk.append(kayit)
    olay_.wait(15)
    return kayit["sonuc"]


def uzak_komut_isle(ctx):
    while _uzak_kuyruk:
        c = _uzak_kuyruk.pop(0)
        try:
            ad, k = c["k"].get("s", "whatsapp"), c["k"]
            sayfa = uzak_sayfa.get(ad)
            if (sayfa is None or sayfa.is_closed()) and c["tip"] != "liste":
                sayfa = ctx.new_page()
                sayfa.goto({"whatsapp": "https://web.whatsapp.com", "facebook": "https://www.facebook.com/",
                            "x": "https://x.com/login", "linkedin": "https://www.linkedin.com/login"}.get(ad, "about:blank"))
                uzak_sayfa[ad] = sayfa
            if c["tip"] == "ekran":
                c["sonuc"] = sayfa.screenshot(type="jpeg", quality=60)
            elif c["tip"] == "tikla":
                sayfa.mouse.click(float(k["x"]), float(k["y"]))
            elif c["tip"] == "yaz":
                sayfa.keyboard.type(str(k.get("metin", "")), delay=30)
            elif c["tip"] == "tus":
                sayfa.keyboard.press(str(k.get("tus", "Enter")))
            elif c["tip"] == "kaydir":
                sayfa.mouse.wheel(0, float(k.get("dy", 600)))
            elif c["tip"] == "git":
                sayfa.goto(str(k.get("url")), wait_until="domcontentloaded")
            elif c["tip"] == "yenile":
                sayfa.reload(wait_until="domcontentloaded")
        except Exception as e:
            c["sonuc"] = None
            olay("SISTEM", "hata", "Uzaktan tarayıcı: %s" % str(e)[:60])
        c["ev"].set()


def eski_tarayicilari_kapat(profil):
    """Onceki surumden kalan, ayni profili kilitleyen tarayicilari kapatir."""
    if os.name != "nt":
        subprocess.run(["pkill", "-f", "tarayici_profili"], timeout=10)
        return
    try:
        komut = ("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe' or Name='msedge.exe'\" | "
                 "Where-Object { $_.CommandLine -like '*tarayici_profili*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        subprocess.run(["powershell", "-NoProfile", "-Command", komut], timeout=20, creationflags=0x08000000)
    except Exception:
        pass


# ===================== CANLI LINK (Cloudflare tuneli) =====================
uzak = {"link": "", "durum": "kapalı"}
CF_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"


def _oturum_anahtari():
    return hashlib.sha256(("titantek|" + str(AYAR.get("uzak_sifre", ""))).encode()).hexdigest()[:32]


def link_yayinla(link):
    for kanal, baslik in ((AYAR.get("link_kanali"), "TITANTEK canli link"), (AYAR.get("telefon_bildirim_kanali"), "Ajan Merkezi canli link")):
        if not kanal:
            continue
        try:
            req = urllib.request.Request("https://ntfy.sh/" + urllib.parse.quote(kanal), data=link.encode("utf-8"),
                                         headers={"Title": baslik, "Click": link, "Tags": "globe_with_meridians"})
            urllib.request.urlopen(req, timeout=15).read()
        except Exception:
            pass


def uzak_erisim_dongu():
    if not AYAR.get("uzak_erisim", True):
        return
    exe = os.path.join(BASE, "cloudflared.exe" if os.name == "nt" else "cloudflared")
    while True:
        try:
            if not os.path.isfile(exe):
                uzak["durum"] = "tünel aracı indiriliyor"
                olay("SISTEM", "bilgi", "Canlı link için tünel aracı indiriliyor (bir kerelik)...")
                req = urllib.request.Request(CF_URL if os.name == "nt" else CF_URL.replace("windows-amd64.exe", "linux-amd64"), headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=120) as yan, open(exe + ".tmp", "wb") as h:
                    shutil.copyfileobj(yan, h)
                os.replace(exe + ".tmp", exe)
                if os.name != "nt":
                    os.chmod(exe, 0o755)
            uzak["durum"] = "bağlanıyor"
            pr = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:%d" % PORT],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=BASE, **({"creationflags": 0x08000000} if os.name == "nt" else {}))
            for satir in iter(pr.stdout.readline, b""):
                m = re.search(rb"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", satir)
                if m and not uzak["link"]:
                    uzak["link"] = m.group(0).decode()
                    uzak["durum"] = "açık"
                    olay("SISTEM", "bulundu", "🌐 CANLI LİNK hazır: " + uzak["link"] + "  (şifre Ayarlar'da)")
                    threading.Thread(target=link_yayinla, args=(uzak["link"],), daemon=True).start()
            pr.wait()
        except Exception as e:
            olay("SISTEM", "hata", "Canlı link açılamadı: %s" % str(e)[:80])
        uzak["link"] = ""
        uzak["durum"] = "yeniden bağlanıyor"
        time.sleep(30)


# ===================== SOHBET YAPAY ZEKASI =====================
# Oncelik: Claude API anahtari varsa Claude; yoksa bilgisayarda calisan Ollama (ucretsiz, Turkce Qwen modeli).
OLLAMA = "http://127.0.0.1:11434"
sohbet_durum = {"motor": "", "kurulum": "", "ilerleme": ""}


def _ram_gb():
    try:
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("y", ctypes.c_ulong), ("t", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong),
                        ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
        m = M(); m.l = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.t / 1024 ** 3
    except Exception:
        return 8


def sohbet_modeli():
    return AYAR.get("sohbet_modeli") or ("qwen2.5:7b" if _ram_gb() >= 15 else "qwen2.5:3b")


def _ollama_istek(yol, veri=None, timeout=10):
    req = urllib.request.Request(OLLAMA + yol, data=json.dumps(veri).encode() if veri is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if veri is not None else "GET")
    return urllib.request.urlopen(req, timeout=timeout)


def ollama_hazir():
    try:
        with _ollama_istek("/api/tags", timeout=3) as y:
            modeller = [m["name"] for m in json.loads(y.read()).get("models", [])]
        return any(m.startswith(sohbet_modeli().split(":")[0]) for m in modeller), True
    except Exception:
        return False, False


def ollama_kur():
    """Ollama'yi kurar ve Turkce modeli indirir (bir kerelik)."""
    try:
        model_var, calisiyor_mu = ollama_hazir()
        if not calisiyor_mu and os.name != "nt":
            sohbet_durum["kurulum"] = "Ollama sunucuda kurulu değil (kurulum betiği kurar)"
            return
        if not calisiyor_mu:
            sohbet_durum["kurulum"] = "Ollama indiriliyor..."
            kur = os.path.join(BASE, "OllamaSetup.exe")
            if not os.path.isfile(kur):
                with urllib.request.urlopen(urllib.request.Request("https://ollama.com/download/OllamaSetup.exe",
                                                                   headers={"User-Agent": "Mozilla/5.0"}), timeout=600) as y, open(kur + ".tmp", "wb") as h:
                    shutil.copyfileobj(y, h)
                os.replace(kur + ".tmp", kur)
            sohbet_durum["kurulum"] = "Ollama kuruluyor (birkaç dakika)..."
            subprocess.run([kur, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=900)
            for _ in range(60):
                if ollama_hazir()[1]:
                    break
                time.sleep(3)
        if not ollama_hazir()[1]:
            yol = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama app.exe")
            if os.path.isfile(yol):
                subprocess.Popen([yol]); time.sleep(10)
        if not ollama_hazir()[0]:
            model = sohbet_modeli()
            sohbet_durum["kurulum"] = "Türkçe model indiriliyor: " + model
            with _ollama_istek("/api/pull", {"model": model, "stream": True}, timeout=7200) as y:
                for satir in y:
                    try:
                        d = json.loads(satir)
                        if d.get("total"):
                            sohbet_durum["ilerleme"] = "%%%d" % (d.get("completed", 0) * 100 // d["total"])
                    except Exception:
                        pass
        sohbet_durum["kurulum"] = "hazır" if ollama_hazir()[0] else "kurulamadı"
        olay("SISTEM", "bilgi", "Sohbet yapay zekâsı: " + sohbet_durum["kurulum"])
    except Exception as e:
        sohbet_durum["kurulum"] = "hata: " + str(e)[:80]
        olay("SISTEM", "hata", "Sohbet yapay zekâsı kurulamadı: %s" % str(e)[:80])


def sohbet_baglam():
    with durum_kilit:
        mus = [x for x in bulunanlar if not x.get("yoksay")][:8]
        kur = [f for f in kurumsal if f.get("durum") == "yeni"][:8]
        kur_s = {d: sum(1 for f in kurumsal if f.get("durum") == d) for d in ("yeni", "arandi", "teklif")}
    ms = "\n".join("- %s | tel: %s | puan: %s | %s" % (x.get("baslik", "")[:90], ", ".join(x.get("telefon") or []) or (x.get("firma") or "-"),
                                                       (x.get("zeka") or {}).get("puan", "?"), x.get("bulundu", "")) for x in mus) or "- (henüz yok)"
    ks = "\n".join("- %s | %s | öneri: %s | tel: %s | mail: %s" % (f["firma"], f["sinyal"], f["hizmet"], ", ".join(f.get("tel") or []) or "-",
                                                                   ", ".join(f.get("mail") or []) or "-") for f in kur) or "- (henüz yok)"
    aktif = sum(1 for v in ajan_durum.values() if v.get("durum") == "TARIYOR")
    return ("Sen TİTANTEK Ajan Merkezi'nin yapay zekâ asistanısın. Kullanıcı firmanın sahibi; arkadaşça, kısa ve sade Türkçe konuş, "
            "uzun açıklama yapma, ona ismiyle hitap etme. Uydurma bilgi verme; bilmediğini söyle.\n"
            "FİRMA: TİTANTEK (Ankara, Sincan). İşler: endüstriyel otomasyon (PLC, SCADA, HMI, makine revizyonu), elektrik tesisatı ve pano, "
            "PDKS/kartlı geçiş/turnike/plaka tanıma, kamera-alarm, akıllı ev/villa/sera otomasyonu, GES, network/fiber, yazılım ve yapay zekâ, "
            "epoksi zemin. Öncelik Ankara, hedef tüm Türkiye. Tel: 0530 340 50 96.\n"
            "PROGRAM DURUMU (%s): %d ajan, %d aktif tarıyor, toplam %d tarama, %d ilan incelendi, %d müşteri kaydı. "
            "Kurumsal: %d yeni, %d arandı, %d teklif verildi. Sürüm %d.\n"
            "SON MÜŞTERİ KAYITLARI:\n%s\nYENİ KURUMSAL FIRSATLAR:\n%s\n"
            "Kullanıcı tarama durdurmak isterse cevabının sonuna [[DURDUR]], başlatmak isterse [[BASLAT]] yaz.") % (
        time.strftime("%d.%m.%Y %H:%M"), len(ajan_durum), aktif, istatistik["tarama"], istatistik["incelenen"], len(bulunanlar),
        kur_s["yeni"], kur_s["arandi"], kur_s["teklif"], SURUM, ms, ks)


def sohbet_cevap(gecmis):
    sistem = sohbet_baglam()
    gecmis = [m for m in gecmis if m.get("role") in ("user", "assistant") and m.get("content")][-12:]
    anahtar = (AYAR.get("claude_api_anahtari") or "").strip()
    if anahtar:
        try:
            req = urllib.request.Request("https://api.anthropic.com/v1/messages", method="POST",
                                         data=json.dumps({"model": AYAR.get("claude_sohbet_modeli", "claude-sonnet-5-5"), "max_tokens": 700,
                                                          "system": sistem, "messages": gecmis}).encode("utf-8"),
                                         headers={"x-api-key": anahtar, "anthropic-version": "2023-06-01", "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as y:
                c = json.loads(y.read().decode("utf-8"))
            sohbet_durum["motor"] = "Claude"
            return "".join(b.get("text", "") for b in c.get("content", []))
        except Exception as e:
            olay("SISTEM", "hata", "Claude sohbet hatası, yerel modele geçiliyor: %s" % str(e)[:60])
    hazir, _ = ollama_hazir()
    if not hazir:
        return None
    with _ollama_istek("/api/chat", {"model": sohbet_modeli(), "stream": False, "options": {"temperature": 0.6, "num_ctx": 4096},
                                     "messages": [{"role": "system", "content": sistem}] + gecmis}, timeout=300) as y:
        c = json.loads(y.read().decode("utf-8"))
    sohbet_durum["motor"] = "Yerel model (" + sohbet_modeli() + ")"
    return c.get("message", {}).get("content", "")


# ===================== SABAH OZETI + TAKIP HATIRLATICI =====================
def gunluk_isler():
    son_ozet = ""
    while True:
        time.sleep(60)
        try:
            bugun = time.strftime("%Y-%m-%d")
            if time.strftime("%H:%M") >= "09:00" and son_ozet != bugun and AYAR.get("sabah_ozeti", True):
                son_ozet = bugun
                with durum_kilit:
                    kur = sorted([f for f in kurumsal if f.get("durum") == "yeni" and (f.get("tel") or f.get("mail"))],
                                 key=lambda f: ((f["sinyal"] == "Doğrudan talep"), f.get("ankara", False), f.get("t", 0)), reverse=True)[:5]
                    mus = sorted([x for x in bulunanlar if not x.get("yoksay") and not x.get("okundu")],
                                 key=lambda x: (x.get("zeka") or {}).get("puan", 0), reverse=True)[:5]
                satir = ["🏢 %s — %s %s" % (f["firma"], f["hizmet"].split(" —")[0][:40], (f.get("tel") or [""])[0]) for f in kur]
                satir += ["👤 %s %s" % (x.get("baslik", "")[:60], (x.get("telefon") or [""])[0]) for x in mus]
                metin = "\n".join(satir) if satir else "Bugün için yeni kayıt yok, ajanlar taramaya devam ediyor."
                telefona_gonder("Günaydın! Bugün aranacaklar (%d)" % len(satir), metin, "")
                olay("SISTEM", "bilgi", "☀ Sabah özeti telefona gönderildi (%d kayıt)" % len(satir))
            with durum_kilit:
                hatir = [f for f in kurumsal if f.get("durum") == "teklif" and not f.get("hatirlatildi")
                         and time.time() - f.get("durum_t", f.get("t", time.time())) > 3 * 86400]
                for f in hatir:
                    f["hatirlatildi"] = True
                if hatir:
                    yaz_json(KURUMSAL_F, kurumsal)
            for f in hatir:
                olay("SISTEM", "bulundu", "⏰ TAKİP: %s firmasına 3 gün önce teklif verildi, aramanın zamanı" % f["firma"])
                telefona_gonder("Takip zamanı: " + f["firma"], "3 gün önce teklif verdin. Bir arayıp sor.\n" + ", ".join(f.get("tel") or []), f.get("web") or "")
        except Exception as e:
            olay("SISTEM", "hata", "Günlük işler: %s" % str(e)[:60])


def disa_aktar_csv(tur):
    import csv, io
    b = io.StringIO()
    w = csv.writer(b, delimiter=";")
    with durum_kilit:
        if tur == "kurumsal":
            w.writerow(["Firma", "Sinyal", "Önerilen hizmet", "Telefon", "E-posta", "Web", "Ankara", "Durum", "Bulundu", "Kaynak"])
            for f in kurumsal:
                w.writerow([f["firma"], f["sinyal"], " · ".join(f.get("hizmetler") or [f["hizmet"]]), ", ".join(f.get("tel") or []),
                            ", ".join(f.get("mail") or []), f.get("web", ""), "Evet" if f.get("ankara") else "", f.get("durum", ""), f.get("bulundu", ""), f.get("link", "")])
        else:
            w.writerow(["İlan", "Kişi", "Telefon", "E-posta", "Profil", "Puan", "Branş", "Ankara", "Kaynak", "Bulundu", "Link"])
            for x in bulunanlar:
                if x.get("yoksay"):
                    continue
                z = x.get("zeka") or {}
                w.writerow([x.get("baslik", ""), x.get("firma", ""), ", ".join(x.get("telefon") or []), ", ".join(x.get("eposta") or []),
                            x.get("profil", ""), z.get("puan", ""), z.get("brans", ""), "Evet" if x.get("ankara") else "", x.get("kaynak", ""), x.get("bulundu", ""), x.get("link", "")])
    return ("\ufeff" + b.getvalue()).encode("utf-8")


def hizli_guncelleme():
    time.sleep(15)
    klasor = os.path.join(BASE, "guncel")
    while True:
        try:
            uzak = json.loads(http_get(GUNCEL_DEPO + "surum.json?t=%d" % time.time(), timeout=10))
            if int(uzak["surum"]) > SURUM:
                olay("SISTEM", "bilgi", "Yeni sürüm %s bulundu, güncelleniyor..." % uzak["surum"])
                veriler = {}
                for ad in ("ajan_merkezi.py", "arayuz.py"):
                    req = urllib.request.Request(GUNCEL_DEPO + ad + "?t=%d" % time.time(), headers={"Cache-Control": "no-cache"})
                    with urllib.request.urlopen(req, timeout=30) as yan:
                        veriler[ad] = yan.read()
                    compile(veriler[ad], ad, "exec")
                os.makedirs(klasor, exist_ok=True)
                for ad, v in veriler.items():
                    with open(os.path.join(klasor, ad + ".yeni"), "wb") as h:
                        h.write(v)
                    os.replace(os.path.join(klasor, ad + ".yeni"), os.path.join(klasor, ad))
                with open(os.path.join(klasor, "surum.json"), "w", encoding="utf-8") as h:
                    json.dump(uzak, h, ensure_ascii=False)
                if getattr(sys, "frozen", False) or os.name != "nt":
                    guvenli_yeniden_baslat()
            elif not getattr(hizli_guncelleme, "ok", False):
                hizli_guncelleme.ok = True
                olay("SISTEM", "bilgi", "Güncelleme bağlantısı çalışıyor (en son sürüm: %s)" % uzak["surum"])
        except Exception as e:
            olay("SISTEM", "hata", "Güncelleme kontrolü yapılamadı: %s" % str(e)[:90])
        time.sleep(120)


# ============================ ZEKA KATMANI ============================
# Puanlama (0-100), brans + aciliyet tanima, hazir mesaj, ve YOKSAY'lardan ogrenen Naive Bayes.
ZEKA_BRANS = {
    "Otomasyon/PLC": ["plc", "otomasyon", "scada", "hmi", "makine", "konveyör", "pres", "panel", "wincc", "revizyon", "cnc"],
    "Elektrik": ["elektrik", "sigorta", "tesisat", "kaçak akım", "priz", "kablo", "pano", "şalter", "trifaze", "aydınlatma", "avize"],
    "PDKS/Geçiş": ["pdks", "personel takip", "mesai", "puantaj", "kartlı", "turnike", "giriş çıkış", "parmak izi", "bariyer", "plaka"],
    "Epoksi/Zemin": ["epoksi", "zemin", "silim", "perdah", "kaplama", "garaj", "otopark"],
    "Yazılım/YZ": ["yazılım", "program", "uygulama", "web", "stok", "envanter", "erp", "crm", "yapay zeka", "chatbot", "barkod"],
    "Güvenlik": ["kamera", "alarm", "cctv", "güvenlik"],
    "Akıllı Ev": ["akıllı ev", "villa", "perde motoru", "termostat", "sera", "sığınak", "havalandırma"],
    "GES/Enerji": ["güneş", "ges", "panel", "inverter", "enerji", "jeneratör"],
    "Network": ["network", "fiber", "internet", "modem", "kabinet", "sunucu", "iot"],
}
ZEKA_ACIL = ["acil", "hemen", "bugün", "yarın", "çalışmıyor", "durdu", "arıza", "yandı", "patladı", "bozuldu", "atıyor", "kesildi"]
ZEKA_BUYUK = ["fabrika", "tesis", "üretim", "hat", "atölye", "şantiye", "otel", "hastane", "okul", "site", "villa", "depo", "kişilik"]
MODEL_F = os.path.join(BASE, "zeka_model.json")
zeka_model = oku_json(MODEL_F, {"iyi": {}, "kotu": {}, "n_iyi": 0, "n_kotu": 0})


def _kelimeler(metin):
    return [w for w in re.findall(r"[a-zçğıöşü]{3,}", metin.lower()) if w not in ("bir", "için", "ile", "var", "bilen", "arkadaşlar", "merhaba", "selam")]


def zeka_ogren(kayit, kotu):
    sinif = "kotu" if kotu else "iyi"
    for w in set(_kelimeler(kayit.get("baslik", "") + " " + kayit.get("ozet", ""))):
        zeka_model[sinif][w] = zeka_model[sinif].get(w, 0) + 1
    zeka_model["n_" + sinif] += 1
    try:
        yaz_json(MODEL_F, zeka_model)
    except Exception:
        pass


def zeka_ret_olasiligi(metin):
    """Yoksaylardan ogrenilen: bu kayit da yoksayilir mi? (0-1). Yeterli ornek yoksa None."""
    ni, nk = zeka_model["n_iyi"], zeka_model["n_kotu"]
    if nk < 5:
        return None
    import math
    lo = math.log((nk + 1) / (ni + 1))
    for w in set(_kelimeler(metin)):
        pk = (zeka_model["kotu"].get(w, 0) + 1) / (nk + 2)
        pi = (zeka_model["iyi"].get(w, 0) + 1) / (ni + 2)
        lo += math.log(pk / pi)
    lo = max(-30, min(30, lo))
    return 1 / (1 + math.exp(-lo))


def claude_karar(metin):
    """Ayarlarda Claude API anahtari varsa ilani gercek yapay zekaya okutur. None = kullanilamadi."""
    anahtar = (AYAR.get("claude_api_anahtari") or "").strip()
    if not anahtar:
        return None
    istem = ("Sen TİTANTEK adlı bir firmanın müşteri bulma asistanısın. Firma şu işleri yapar: elektrik tesisatı/arıza, pano, "
             "endüstriyel otomasyon (PLC, SCADA, HMI, makine revizyonu), yazılım ve yapay zekâ, PDKS/kartlı geçiş/turnike/plaka tanıma, "
             "kamera/alarm, akıllı ev/villa/sera otomasyonu, GES/güneş enerjisi, network/fiber, epoksi zemin/beton silim.\n"
             "Aşağıdaki paylaşım, birinin bu hizmetlerden birini SATIN ALMAK / YAPTIRMAK istediği gerçek bir müşteri talebi mi? "
             "Satış ilanı, reklam, kiralık/satılık mülk, iş arayan kişi, eleman ilanı, sohbet ise HAYIR.\n"
             "Sadece şu JSON'u yaz: {\"talep\": true/false, \"brans\": \"...\", \"ozet\": \"en fazla 12 kelime\", \"aciliyet\": \"yüksek/orta/düşük\"}\n\n"
             "Paylaşım:\n" + metin[:1500])
    try:
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", method="POST",
                                     data=json.dumps({"model": AYAR.get("claude_model", "claude-haiku-5-5"), "max_tokens": 150,
                                                      "messages": [{"role": "user", "content": istem}]}).encode("utf-8"),
                                     headers={"x-api-key": anahtar, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=25) as yan:
            cevap = json.loads(yan.read().decode("utf-8"))
        yazi = "".join(b.get("text", "") for b in cevap.get("content", []))
        m = re.search(r"\{.*\}", yazi, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception as e:
        olay("SISTEM", "hata", "Yapay zekâ (Claude) çağrısı başarısız: %s" % str(e)[:80])
        return None


def zeka_degerlendir(k):
    metin = tr_kucuk(k.get("baslik", "") + " " + k.get("ozet", ""))
    neden = []
    puan = 30
    brans = max(ZEKA_BRANS, key=lambda b: sum(1 for w in ZEKA_BRANS[b] if w in metin))
    if not any(w in metin for w in ZEKA_BRANS[brans]):
        brans = "Genel"
    else:
        puan += 15
    if k.get("telefon"):
        puan += 25; neden.append("doğrudan telefon var")
    elif k.get("firma"):
        puan += 15; neden.append("kişiye WhatsApp/Facebook'tan ulaşılabilir")
    elif k.get("profil"):
        puan += 10; neden.append("Facebook profili var")
    if k.get("ankara"):
        puan += 15; neden.append("Ankara (öncelikli bölge)")
    acil = [w for w in ZEKA_ACIL if w in metin]
    if acil:
        puan += 15; neden.append("acil iş (" + acil[0] + ")")
    buyuk = [w for w in ZEKA_BUYUK if w in metin]
    if buyuk:
        puan += 10; neden.append("büyük iş ihtimali (" + buyuk[0] + ")")
    try:
        mp = model_olasilik(k.get("baslik", "") + " " + k.get("ozet", ""))
        puan += int((mp - 0.5) * 30)
        neden.insert(0, "🧠 Yapay zekâ: %%%d müşteri" % int(mp * 100))
    except Exception:
        pass
    yz = k.get("yz") or {}
    if yz.get("brans"):
        neden.insert(0, "🤖 Claude: " + (yz.get("ozet") or "gerçek müşteri talebi"))
        puan += 10
        if str(yz.get("aciliyet", "")).startswith("yüksek") and not acil:
            puan += 10; acil = ["yapay zekâ: acil"]
    ret = zeka_ret_olasiligi(metin)
    if ret is not None:
        puan -= int((ret - 0.5) * 40)
        if ret > 0.7:
            neden.append("senin yoksaydıklarına benziyor")
    puan = max(1, min(100, puan))
    seviye = "YÜKSEK" if puan >= 75 else "ORTA" if puan >= 50 else "DÜŞÜK"
    konu = {"Otomasyon/PLC": "otomasyon / PLC", "Elektrik": "elektrik", "PDKS/Geçiş": "personel takip (PDKS) / kartlı geçiş",
            "Epoksi/Zemin": "epoksi zemin", "Yazılım/YZ": "yazılım", "Güvenlik": "kamera / alarm", "Akıllı Ev": "akıllı ev",
            "GES/Enerji": "güneş enerjisi", "Network": "network / internet altyapı", "Genel": "teknik"}[brans]
    ad = (k.get("firma") or "").split(" ")[0] if k.get("firma") and not re.search(r"\d", k.get("firma")) else ""
    mesaj = ("Merhaba%s, %s ihtiyacınızla ilgili paylaşımınızı gördüm. TİTANTEK olarak bu alanda %s hizmet veriyoruz. "
             "Uygunsanız kısaca detayları konuşup size net bir fiyat verebiliriz. İyi çalışmalar. — TİTANTEK, 0530 340 50 96") % (
        " " + ad if ad else "", konu, "Ankara'da yerinde" if k.get("ankara") else "Türkiye genelinde (gerekirse uzaktan devreye alma ile)")
    wa = ""
    if k.get("telefon"):
        rakam = re.sub(r"\D", "", k["telefon"][0])
        rakam = "90" + rakam[-10:]
        wa = "https://wa.me/%s?text=%s" % (rakam, urllib.parse.quote(mesaj))
    k.update(zeka={"puan": puan, "seviye": seviye, "brans": brans, "acil": bool(acil), "neden": neden,
                   "mesaj": mesaj, "wa": wa, "ret": round(ret, 2) if ret is not None else None})
    # Ogrenilmis: cok buyuk ihtimalle yoksayacagin seyleri kendisi ikinci sayfaya atar
    if ret is not None and ret > 0.9 and not k.get("yoksay"):
        k["yoksay"] = True
        k["zeka_yoksaydi"] = True
    return k


def eski_kayitlari_temizle():
    """Yeni filtrelere uymayan eski kayitlari (satici ilanlari vb.) listeden atar."""
    with durum_kilit:
        once = len(bulunanlar)
        kalan = []
        for x in bulunanlar:
            metin = tr_kucuk(x.get("baslik", "") + " " + x.get("ozet", ""))
            if not karar_ver(metin)[0]:
                continue
            kalan.append(x)
        bulunanlar[:] = kalan
        istatistik["bulunan"] = len(bulunanlar)
        if len(kalan) != once:
            yaz_json(BULUNAN_F, bulunanlar)
    if once != len(kalan):
        olay("SISTEM", "bilgi", "%d uygunsuz eski kayıt (satış ilanı vb.) temizlendi" % (once - len(kalan)))


def main():
    threading.Thread(target=uzak_erisim_dongu, daemon=True).start()
    threading.Thread(target=kurumsal_iletisim_dongu, daemon=True).start()
    threading.Thread(target=gunluk_isler, daemon=True).start()
    with durum_kilit:
        ajan_sinyal = {a["sinyal"]: a for a in KURUMSAL_AJANLAR}
        once = len(kurumsal)
        kurumsal[:] = [f for f in kurumsal if f.get("durum") != "yeni" or not kurumsal_red(ajan_sinyal.get(f["sinyal"], KURUMSAL_AJANLAR[0]),
                       {"baslik": (f.get("sinyaller") or [""])[0], "link": f.get("link", ""), "ozet": ""}, f["firma"])]
        if len(kurumsal) != once:
            yaz_json(KURUMSAL_F, kurumsal)
            olay("SISTEM", "bilgi", "%d uygunsuz kurumsal kayıt (rakip/satıcı/sayfa adı) temizlendi" % (once - len(kurumsal)))
        for f in kurumsal:
            if not f.get("web") and not f.get("tel") and not f.get("mail") and f.get("durum") != "yoksay":
                _kurumsal_kuyruk.append(f["id"])
    eski_kayitlari_temizle()
    with durum_kilit:
        for x in bulunanlar:
            if "zeka" not in x:
                zeka_degerlendir(x)
    threading.Thread(target=hizli_guncelleme, daemon=True).start()
    for k in ("WHATSAPP", "FACEBOOK", "INSTAGRAM", "X", "LINKEDIN", "FBGRUP"):
        ajan_durum[k] = {"durum": "BEKLEMEDE", "sorgu": "Tarayıcıda sayfa açılınca izler", "kaynak": "", "sayac": 0, "bulunan": 0}
    threading.Thread(target=grup_bulucu, daemon=True).start()
    if "--tarayici-yok" not in sys.argv:
        threading.Thread(target=gozcu_tarayici, daemon=True).start()
    for i, a in enumerate(AJANLAR):
        ajan_durum[a["id"]] = {"durum": "HAZIRLANIYOR", "sorgu": "", "kaynak": "", "sayac": 0, "bulunan": 0}
        threading.Thread(target=ajan_dongu, args=(a, 2 + i * 2), daemon=True).start()
    olay("SISTEM", "bilgi", "TITANTEK Ajan Merkezi başlatıldı — %d ajan göreve çıkıyor" % len(AJANLAR))
    for _ in range(30):   # guncelleme sonrasi eski surum kapanana kadar bekle
        try:
            srv = ThreadingHTTPServer(("0.0.0.0" if SUNUCU else "127.0.0.1", PORT), H)
            break
        except OSError:
            time.sleep(1)
    olay("SISTEM", "bilgi", "Sürüm %d çalışıyor" % SURUM)
    if not SUNUCU and "--pencere-yok" not in sys.argv and "--guncelleme-sonrasi" not in sys.argv:
        threading.Timer(1.0, pencere_ac, args=("http://127.0.0.1:%d/" % PORT,)).start()
    print("TITANTEK Ajan Merkezi calisiyor: http://127.0.0.1:%d  (kapatmak icin bu pencereyi kapatin)" % PORT)
    srv.serve_forever()


if __name__ == "__main__":
    main()
