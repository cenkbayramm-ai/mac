import requests
import urllib3
import re
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS_BASE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"
}

ANDRO_CHANNELS = [
    ("androstreamlivebiraz1", "BeIN Sports 1"),
    ("androstreamlivebs1", "BeIN Sports 1 (Yedek)"),
    ("androstreamlivebs2", "BeIN Sports 2"),
    ("androstreamlivebs3", "BeIN Sports 3"),
    ("androstreamlivebs4", "BeIN Sports 4"),
    ("androstreamlivebs5", "BeIN Sports 5"),
    ("androstreamlivebsm1", "BeIN Sports Max 1"),
    ("androstreamlivebsm2", "BeIN Sports Max 2"),
    ("androstreamlivess1", "S Sport 1"),
    ("androstreamlivess2", "S Sport 2"),
    ("androstreamlivets", "Tivibu Sport HD"),
    ("androstreamlivets1", "Tivibu Sport 1"),
    ("androstreamlivets2", "Tivibu Sport 2"),
    ("androstreamlivets3", "Tivibu Sport 3"),
    ("androstreamlivets4", "Tivibu Sport 4"),
    ("androstreamlivesm1", "Smart Sport 1"),
    ("androstreamlivesm2", "Smart Sport 2"),
    ("androstreamlivees1", "Eurosport 1"),
    ("androstreamlivees2", "Eurosport 2"),
    ("androstreamlivetb", "Tabii HD"),
    ("androstreamlivetb1", "Tabii 1"),
    ("androstreamlivetb2", "Tabii 2"),
    ("androstreamlivetb3", "Tabii 3"),
    ("androstreamlivetb4", "Tabii 4"),
    ("androstreamlivetb5", "Tabii 5"),
    ("androstreamlivetb6", "Tabii 6"),
    ("androstreamlivetb7", "Tabii 7"),
    ("androstreamlivetb8", "Tabii 8"),
    ("androstreamliveexn", "Exxen HD"),
    ("androstreamliveexn1", "Exxen 1"),
    ("androstreamliveexn2", "Exxen 2"),
    ("androstreamliveexn3", "Exxen 3"),
    ("androstreamliveexn4", "Exxen 4"),
    ("androstreamliveexn5", "Exxen 5"),
    ("androstreamliveexn6", "Exxen 6"),
    ("androstreamliveexn7", "Exxen 7"),
    ("androstreamliveexn8", "Exxen 8"),
]

def load_config():
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)

def find_andro_host(cfg):
    andro = cfg.get("andro", {})
    referer = andro.get("referer", "")
    pattern = re.compile(andro.get("host_regex", r"https?://andro\.[a-zA-Z0-9-]+\.click"))

    for url in andro.get("source_urls", []):
        try:
            headers = dict(HEADERS_BASE)
            if referer:
                headers["Referer"] = referer
            r = requests.get(url, headers=headers, verify=False, timeout=10)
            if r.status_code == 200:
                m = pattern.search(r.text)
                if m:
                    host = m.group(0).rstrip("/")
                    if host_calisiyor(host, andro):
                        print(f"[ANDRO HOST] Kaynaktan bulundu: {host}")
                        return host
        except Exception as e:
            print(f"[ANDRO KAYNAK HATA] {url}: {e}")

    for host in andro.get("fallback_hosts", []):
        if host_calisiyor(host, andro):
            print(f"[ANDRO HOST] Fallback çalışıyor: {host}")
            return host

    return None

def host_calisiyor(host, andro):
    referer = andro.get("referer", "")
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    test_url = f"{host}/checklist/batutest.m3u8"
    try:
        r = requests.get(test_url, headers=headers, verify=False, timeout=5)
        if r.status_code == 200 and "#EXTM3U" in r.text and "tiktokcdn" not in r.text:
            return True
    except Exception:
        pass
    return False

def test_andro_channel(host, cid, name, referer):
    url = f"{host}/checklist/{cid}.m3u8"
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    try:
        r = requests.get(url, headers=headers, verify=False, timeout=5)
        if r.status_code == 200 and "#EXTM3U" in r.text and "tiktokcdn" not in r.text:
            return name, url
    except Exception:
        pass
    return None

def build_andro(cfg):
    andro = cfg.get("andro", {})
    host = find_andro_host(cfg)
    if not host:
        print("[ANDRO] Uygun host bulunamadı.")
        return []

    referer = andro.get("referer", "")
    sonuclar = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(test_andro_channel, host, cid, name, referer)
                for cid, name in ANDRO_CHANNELS]
        for f in as_completed(futs):
            res = f.result()
            if res:
                print(f"[ANDRO CALISIYOR] {res[0]}")
                sonuclar.append(res)
    write_m3u(andro.get("output_file", "andro-panel.m3u"), "Andro-Panel", sonuclar, referer)
    return sonuclar

def m3u8_gecerli_mi(url, referer=None):
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    try:
        r = requests.get(url, headers=headers, verify=False, timeout=6)
        if r.status_code == 200 and ("#EXTM3U" in r.text or "#EXTINF" in r.text):
            return True
    except Exception:
        pass
    return False

def build_direct(cfg):
    sonuclar = []
    for ch in cfg.get("direct_m3u8_channels", []):
        name = ch.get("name", "Bilinmeyen")
        url = ch.get("url")
        referer = ch.get("referer", "")
        if url and m3u8_gecerli_mi(url, referer):
            print(f"[DIRECT CALISIYOR] {name}")
            sonuclar.append((name, url))
        else:
            print(f"[DIRECT HATA] {name}")
    if sonuclar:
        write_m3u("direct-panel.m3u", "Ozel-Panel", sonuclar, cfg.get("andro", {}).get("referer", ""))
    return sonuclar

def build_scan_sites(cfg):
    for site in cfg.get("scan_sites", []):
        site_url = site.get("site_url")
        referer = site.get("referer", site_url)
        group = site.get("group", "Scan-Panel")
        out = site.get("output_file", "scan-panel.m3u")
        sonuclar = []
        try:
            headers = dict(HEADERS_BASE)
            headers["Referer"] = referer
            r = requests.get(site_url, headers=headers, verify=False, timeout=10)
            if r.status_code == 200:
                html = r.text
                # m3u8 linklerini bul
                m3u8ler = set(re.findall(r'https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*', html))
                for u in m3u8ler:
                    if m3u8_gecerli_mi(u, referer):
                        sonuclar.append((f"{group} Kanal {len(sonuclar)+1}", u))
                # andro host varsa onu da fallback olarak ekleyebiliriz (opsiyonel)
        except Exception as e:
            print(f"[SCAN HATA] {site_url}: {e}")

        if sonuclar:
            write_m3u(out, group, sonuclar, referer)
    return

def write_m3u(filename, group, items, referer):
    if not items:
        return
    with open(filename, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for name, url in items:
            f.write(f'#EXTINF:-1 group-title="{group}", {name}\n')
            if referer:
                f.write(f"#EXTVLCOPT:http-referrer={referer}\n")
            f.write(f"#EXTVLCOPT:http-user-agent={HEADERS_BASE['User-Agent']}\n")
            f.write(f"{url}\n\n")
    print(f"[YAZILDI] {filename} ({len(items)} kanal)")

def main():
    cfg = load_config()
    build_andro(cfg)
    build_direct(cfg)
    build_scan_sites(cfg)

if __name__ == "__main__":
    main()
