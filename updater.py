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

DEFAULT_ANDRO_CHANNELS = [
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
    ("androstreamlivets1", "Tivibu Spor 1"),
    ("androstreamlivets2", "Tivibu Spor 2"),
    ("androstreamlivets3", "Tivibu Spor 3"),
    ("androstreamlivets4", "Tivibu Spor 4"),
    ("androstreamlivesm1", "Smart Spor 1"),
    ("androstreamlivesm2", "Smart Spor 2"),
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
    ("batutest", "Test Yayini"),
]


def load_config():
    if not os.path.exists("config.json"):
        return {}
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)


def is_valid_m3u8(url, referer=None):
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    try:
        r = requests.get(url, headers=headers, verify=False, timeout=(3, 5), stream=True)
        if r.status_code != 200:
            return False
        chunk = next(r.iter_content(chunk_size=2048), b"").decode("utf-8", errors="ignore")
        r.close()
        if "tiktokcdn" in chunk or ".image" in chunk:
            return False
        return ("#EXTM3U" in chunk) or ("#EXTINF" in chunk) or (".ts" in chunk)
    except Exception:
        return False


def host_calisiyor(host, referer):
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    for path in ("/checklist/androstreamlivebs1.m3u8", "/checklist/batutest.m3u8"):
        try:
            r = requests.get(host.rstrip("/") + path, headers=headers, verify=False, timeout=4)
            if r.status_code == 200 and "#EXTM3U" in r.text and "tiktokcdn" not in r.text:
                return True
        except Exception:
            pass
    return False


def find_andro_host(cfg):
    andro = cfg.get("andro", {})
    referer = andro.get("referer", "")
    pattern = re.compile(andro.get("host_regex", r"https?://andro\.[a-zA-Z0-9-]+\.click"))

    # 1) Kaynak sitelerden ara
    for url in andro.get("source_urls", []):
        try:
            headers = dict(HEADERS_BASE)
            if referer:
                headers["Referer"] = referer
            r = requests.get(url, headers=headers, verify=False, timeout=8)
            if r.status_code == 200:
                m = pattern.search(r.text)
                if m:
                    host = m.group(0).rstrip("/")
                    if host_calisiyor(host, referer):
                        print(f"[ANDRO] Kaynaktan bulundu: {host}")
                        return host
        except Exception as e:
            print(f"[ANDRO KAYNAK HATA] {url}: {e}")

    # 2) Fallback hostları dene
    for host in andro.get("fallback_hosts", []):
        if host_calisiyor(host, referer):
            print(f"[ANDRO] Fallback çalışıyor: {host}")
            return host

    # 3) İsteğe bağlı sayı aralığı tara (paralel)
    rng = andro.get("scan_range")
    if rng and len(rng) == 2:
        print(f"[ANDRO] Sayı aralığı taranıyor: {rng[0]}..{rng[1]}")
        adaylar = [f"https://andro.lordy{i}.click" for i in range(rng[0], rng[1] + 1)]
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = {ex.submit(host_calisiyor, h, referer): h for h in adaylar}
            for f in as_completed(futs):
                if f.result():
                    host = futs[f]
                    print(f"[ANDRO] Taramada bulundu: {host}")
                    return host

    return None


def test_andro_channel(host, cid, name, referer):
    url = f"{host.rstrip('/')}/checklist/{cid}.m3u8"
    if is_valid_m3u8(url, referer):
        return (name, url)
    return None


def build_andro(cfg):
    andro = cfg.get("andro", {})
    host = find_andro_host(cfg)
    if not host:
        print("[ANDRO] Çalışan host bulunamadı.")
        return

    referer = andro.get("referer", "")
    kanallar = DEFAULT_ANDRO_CHANNELS
    sonuclar = []

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(test_andro_channel, host, cid, name, referer) for cid, name in kanallar]
        for f in as_completed(futs):
            res = f.result()
            if res:
                print(f"[ANDRO CALISIYOR] {res[0]}")
                sonuclar.append(res)

    write_m3u(andro.get("output_file", "andro-panel.m3u"), "Andro-Panel", sonuclar, referer)


def build_jsistem(cfg):
    js = cfg.get("jsistem", {})
    if not js.get("enabled"):
        return
    host = js.get("stream_host", "").rstrip("/")
    referer = js.get("referer", "")
    channels = js.get("channels", [])
    if not host or not channels:
        return

    sonuclar = []
    def test_one(cid, name):
        for yap in ("/{cid}/main.m3u8", "/{cid}/index.m3u8", "/{cid}/playlist.m3u8"):
            u = host + yap.format(cid=cid)
            if is_valid_m3u8(u, referer):
                return (name, u)
        return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(test_one, cid, name) for cid, name in channels]
        for f in as_completed(futs):
            res = f.result()
            if res:
                print(f"[JSISTEM CALISIYOR] {res[0]}")
                sonuclar.append(res)

    write_m3u(js.get("output_file", "jsistem-panel.m3u"), "TaraftariumPro", sonuclar, referer)


def build_direct(cfg):
    sonuclar = []
    for ch in cfg.get("direct_m3u8_channels", []):
        if not ch.get("enabled", True):
            continue
        name = ch.get("name", "Bilinmeyen")
        url = ch.get("url")
        referer = ch.get("referer", "")
        if url and is_valid_m3u8(url, referer):
            print(f"[DIRECT CALISIYOR] {name}")
            sonuclar.append((name, url))
        else:
            print(f"[DIRECT HATA] {name}")

    if sonuclar:
        write_m3u("direct-panel.m3u", "Ozel-Panel", sonuclar, "")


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
                # Doğrudan m3u8
                for u in set(re.findall(r'https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*', html)):
                    if is_valid_m3u8(u, referer):
                        sonuclar.append((f"{group} Kanal {len(sonuclar)+1}", u))
                # jsistem hostları
                for m in set(re.findall(r'https?://jsistem[^\s"\'<>/]+', html)):
                    js_host = m.rstrip("/")
                    # config'deki jsistem kanallarını bu hostta dene
                    js_ch = cfg.get("jsistem", {}).get("channels", [])
                    for cid, cname in js_ch:
                        for yap in ("/{cid}/main.m3u8", "/{cid}/index.m3u8"):
                            u = js_host + yap.format(cid=cid)
                            if is_valid_m3u8(u, referer):
                                sonuclar.append((cname, u))
        except Exception as e:
            print(f"[SCAN HATA] {site_url}: {e}")

        if sonuclar:
            write_m3u(out, group, sonuclar, referer)


def write_m3u(filename, group, items, referer):
    if not items:
        return
    with open(filename, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for name, url in items:
            f.write(f'#EXTINF:-1 tvg-logo="https://i.hizliresim.com/8xzjgqv.jpg" group-title="{group}", {name}\n')
            if referer:
                f.write(f"#EXTVLCOPT:http-referrer={referer}\n")
            f.write(f"#EXTVLCOPT:http-user-agent={HEADERS_BASE['User-Agent']}\n")
            f.write(f"{url}\n\n")
    print(f"[YAZILDI] {filename} ({len(items)} kanal)")


def main():
    cfg = load_config()
    build_andro(cfg)
    build_jsistem(cfg)
    build_direct(cfg)
    build_scan_sites(cfg)


if __name__ == "__main__":
    main()
