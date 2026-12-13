# -*- coding: utf-8 -*-
"""TITANTEK Ajan Merkezi baslatici + OTOMATIK GUNCELLEME.
Acilista ve her saat GitHub'daki surumu kontrol eder; yeni surum varsa indirir ve kendini yeniden baslatir.
Exe bir kere kurulur, sonraki tum gelistirmeler internetten gelir."""
import os, sys, json, time, threading, subprocess, urllib.request, importlib.util

DEPO = os.environ.get("TT_DEPO", "https://raw.githubusercontent.com/azon222/titantek-ajan-guncelleme/main/")
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
GUNCEL = os.path.join(BASE, "guncel")
DOSYALAR = ["ajan_merkezi.py", "arayuz.py"]


def yerel_surum():
    try:
        with open(os.path.join(GUNCEL, "surum.json"), encoding="utf-8") as h:
            return int(json.load(h)["surum"])
    except Exception:
        return 0


def indir(ad, timeout=20):
    req = urllib.request.Request(DEPO + ad + "?t=%d" % time.time(), headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def guncelle():
    """Yeni surum indirildiyse True."""
    try:
        uzak = json.loads(indir("surum.json", 10).decode("utf-8"))
        if int(uzak["surum"]) <= yerel_surum():
            return False
        veriler = {ad: indir(ad) for ad in DOSYALAR}
        for ad, v in veriler.items():
            compile(v, ad, "exec")  # bozuk dosya inmesin
        os.makedirs(GUNCEL, exist_ok=True)
        onceki = os.path.join(GUNCEL, "onceki")
        os.makedirs(onceki, exist_ok=True)
        for ad in DOSYALAR + ["surum.json"]:   # geri donus icin bir onceki surum saklanir
            if os.path.isfile(os.path.join(GUNCEL, ad)):
                with open(os.path.join(GUNCEL, ad), "rb") as h1, open(os.path.join(onceki, ad), "wb") as h2:
                    h2.write(h1.read())
        for ad, v in veriler.items():
            with open(os.path.join(GUNCEL, ad + ".yeni"), "wb") as h:
                h.write(v)
        for ad in DOSYALAR:
            os.replace(os.path.join(GUNCEL, ad + ".yeni"), os.path.join(GUNCEL, ad))
        with open(os.path.join(GUNCEL, "surum.json"), "w", encoding="utf-8") as h:
            json.dump(uzak, h, ensure_ascii=False)
        return True
    except Exception:
        return False


def yukle(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    sys.modules[ad] = m
    spec.loader.exec_module(m)
    return m


def yeniden_baslat():
    if os.name != "nt" and not getattr(sys, "frozen", False):
        os._exit(3)  # Linux: systemd yeniden baslatir
    args = [sys.executable] + ([] if getattr(sys, "frozen", False) else [os.path.abspath(__file__)]) + ["--guncelleme-sonrasi"]
    subprocess.Popen(args, cwd=BASE)
    os._exit(0)


def saatlik_kontrol():
    while True:
        time.sleep(120)
        if guncelle():
            yeniden_baslat()


COKME_F = os.path.join(GUNCEL, "baslangiclar.json")


def cokme_korumasi():
    """3 dakikada 3 kez ust uste acilip kapandiysa bir onceki calisan surume don."""
    try:
        os.makedirs(GUNCEL, exist_ok=True)
        try:
            with open(COKME_F) as h:
                l = [t for t in json.load(h) if time.time() - t < 180]
        except Exception:
            l = []
        l.append(time.time())
        onceki = os.path.join(GUNCEL, "onceki")
        if len(l) >= 3 and os.path.isfile(os.path.join(onceki, "ajan_merkezi.py")):
            for ad in DOSYALAR + ["surum.json"]:
                if os.path.isfile(os.path.join(onceki, ad)):
                    with open(os.path.join(onceki, ad), "rb") as h1, open(os.path.join(GUNCEL, ad), "wb") as h2:
                        h2.write(h1.read())
            l = []
        with open(COKME_F, "w") as h:
            json.dump(l, h)
    except Exception:
        pass

    def temizle():
        time.sleep(120)
        try:
            with open(COKME_F, "w") as h:
                json.dump([], h)
        except Exception:
            pass
    threading.Thread(target=temizle, daemon=True).start()


def main():
    cokme_korumasi()
    guncelle()
    if os.path.isfile(os.path.join(GUNCEL, "ajan_merkezi.py")) and os.path.isfile(os.path.join(GUNCEL, "arayuz.py")):
        try:
            yukle("arayuz", os.path.join(GUNCEL, "arayuz.py"))
            am = yukle("ajan_merkezi", os.path.join(GUNCEL, "ajan_merkezi.py"))
        except Exception:
            import arayuz, ajan_merkezi as am  # indirilen bozuksa programin icindeki
    else:
        sys.path.insert(0, BASE)
        import arayuz, ajan_merkezi as am
    threading.Thread(target=saatlik_kontrol, daemon=True).start()
    am.main()


if __name__ == "__main__":
    main()
