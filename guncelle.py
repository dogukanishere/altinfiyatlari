import json
from datetime import datetime, timezone, timedelta
import urllib.request

NADIR_URL = "https://www.nadirdoviz.com/api/KurOku"
NADIR_HEADERS = {
    "accept": "*/*",
    "accept-language": "tr,en-US;q=0.9,en;q=0.8",
    "content-type": "application/json; charset=utf-8",
    "origin": "https://www.nadirdoviz.com",
    "referer": "https://www.nadirdoviz.com/",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
}
NADIR_PAYLOAD = json.dumps({
    "grupId": None,
    "kayitSayisi": None,
    "grupListYukle": False,
    "ilkGrupKurlariGetir": False,
    "anahtar": "1397x2684y3971z6842",
    "bolgeMarjListesiniBellegeYukle": False,
    "sessionId": ""
}).encode("utf-8")


def fetch_nadir_doviz() -> list:
    req = urllib.request.Request(
        NADIR_URL,
        data=NADIR_PAYLOAD,
        headers=NADIR_HEADERS,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list):
            return data
        for key in ("list", "data", "kurlar", "result", "items"):
            if key in data and isinstance(data[key], list):
                return data[key]
        return []


def get_spot_ons_usd() -> float:
    req = urllib.request.Request(
        "https://api.gold-api.com/price/XAU",
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return float(data["price"])


def find_parite(kurlar: list, candidates: tuple) -> dict | None:
    for item in kurlar:
        parite = str(item.get("parite", "")).upper().strip()
        if parite in candidates:
            return item
    return None


def main():
    kurlar = fetch_nadir_doviz()

    altin_tl = find_parite(kurlar, ("ALTIN/TL", "HAS/TL", "GA/TL", "XAU/TRY", "AU/TL"))
    usd_try_item = find_parite(kurlar, ("USD/TL", "USD/TRY"))
    ons_item = find_parite(kurlar, ("XAU/USD", "ALTIN/ONS", "ONS"))

    if not altin_tl:
        mevcut = [x.get("parite") for x in kurlar]
        raise ValueError(f"Altın/TL paritesi bulunamadı. Gelen tüm pariteler: {mevcut}")

    piyasa_alis = float(altin_tl.get("alisEkran") or altin_tl["alis"])
    piyasa_satis = float(altin_tl.get("satisEkran") or altin_tl["satis"])

    if usd_try_item:
        usd_try = float(usd_try_item.get("satisEkran") or usd_try_item["satis"])
    else:
        raise ValueError("USD/TL paritesi bulunamadı.")

    if ons_item:
        ons_usd = float(ons_item.get("satisEkran") or ons_item["satis"])
    else:
        ons_usd = get_spot_ons_usd()

    # 24 Ayar Gram Altının Gerçek (Teorik) Değeri
    teorik_gram = (ons_usd / 31.1035) * usd_try

    # Makas Hesabı (Kapalıçarşı Satış - Gerçek Değer)
    makas_tl = piyasa_satis - teorik_gram
    makas_yuzde = (makas_tl / teorik_gram) * 100

    # Türkiye Senaryosuna Göre Gerçekçi Marj Eşikleri
    if makas_yuzde <= 1.2:
        durum = "DÜŞÜK"
        renk = "green"
        mesaj = "Kapalıçarşı makası dünya piyasasına oldukça yakın ve uygun seviyede."
    elif makas_yuzde <= 4.0:
        durum = "NORMAL"
        renk = "yellow"
        mesaj = "Türkiye fiziki piyasa şartlarına göre olağan marj aralığında."
    else:
        durum = "YÜKSEK"
        renk = "red"
        mesaj = "Makas ciddi açılmış. Alımda dünya fiyatının çok üzerinde prim ödüyorsunuz."

    tr_now = datetime.now(timezone(timedelta(hours=3)))

    output = {
        "son_guncelleme": tr_now.strftime("%d.%m.%Y %H:%M"),
        "ons_usd": round(ons_usd, 2),
        "usd_try": round(usd_try, 4),
        "teorik_gram": round(teorik_gram, 2),
        "piyasa_alis": round(piyasa_alis, 2),
        "piyasa_satis": round(piyasa_satis, 2),
        "makas_tl": round(makas_tl, 2),
        "makas_yuzde": round(makas_yuzde, 2),
        "durum": durum,
        "renk": renk,
        "mesaj": mesaj,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("data.json güncellendi:", output)


if __name__ == "__main__":
    main()
