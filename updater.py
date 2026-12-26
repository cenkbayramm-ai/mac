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

LOGO = "https://i.hizliresim.com/8xzjgqv.jpg"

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
    ("mahsuntok", "Mahsun Ozel"),
]

OLD_BACKUPS = {"mac.m3u", "deathless-selcuk.m3u", "DeaTHLesS-andro-panel.m3u"}


def normalize_url(u):
    if not u or not isinstance(u, str):
        return ""
    u = u.strip()
    if not u.startswith("http://") and not u.startswith("https://"):
        u = "https://" + u
    return u


def load_config():
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)


def write_m3u(filename, group, items, referer):
    if not items:
        print(f"[YAZILMADI] {filename} (0 kanal)")
        return
    with open(filename, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for name, url in items:
            f.write(f'#EXTINF:-1 tvg-logo="{LOGO}" group-title="{group}", {name}\n')
            if referer:
                f.write(f"#EXTVLCOPT:http-referrer={referer}\n")
            f.write(f"#EXTVLCOPT:http-user-agent={HEADERS_BASE['User-Agent']}\n")
            f.write(f"{url}\n\n")
    print(f"[YAZILDI] {filename} ({len(items)} kanal)")


# ---------- ANDRO ----------
def host_calisiyor(host, referer):
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    test_urls = [
        f"{host}/checklist/batutest.m3u8",
        f"{host}/checklist/mahsuntok.m3u8",
        f"{host}/checklist/androstreamlivebs1.m3u8",
    ]
    for u in test_urls:
        try:
            r = requests.get(u, headers=headers, verify=False, timeout=4)
            if r.status_code == 200 and "#EXTM3U" in r.text and "tiktokcdn" not in r.text:
                return True
        except Exception:
            pass
    return False


def find_andro_host(cfg):
    andro = cfg.get("andro", {})
    referer = normalize_url(andro.get("referer", ""))
    pattern = re.compile(andro.get("host_regex", r"https?://andro\.[a-zA-Z0-9-]+\.click"))

    # 1) Kaynak sitelerden host bul
    for url in andro.get("source_urls", []):
        url = normalize_url(url)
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
                        print(f"[ANDRO HOST] {host}")
                        return host
        except Exception as e:
            print(f"[ANDRO KAYNAK HATA] {url}: {e}")

    # 2) Statik fallback hostlar
    for host in andro.get("fallback_hosts", []):
        host = normalize_url(host).rstrip("/")
        if host_calisiyor(host, referer):
            print(f"[ANDRO HOST] fallback: {host}")
            return host

    # 3) Otomatik lordy sayı taraması (250-350)
    print("[ANDRO] Kaynaklar basarisiz, lordy sayilari taranıyor (250-350)...")
    hosts = [f"https://andro.lordy{i}.click" for i in range(250, 351)]

    def check(h):
        return h if host_calisiyor(h, referer) else None

    with ThreadPoolExecutor(max_workers=15) as ex:
        futs = [ex.submit(check, h) for h in hosts]
        for f in as_completed(futs):
            res = f.result()
            if res:
                print(f"[ANDRO HOST] Otomatik bulundu: {res}")
                return res

    return None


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
        print("[ANDRO] host bulunamadi")
        return
    referer = normalize_url(andro.get("referer", ""))
    items = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(test_andro_channel, host, cid, name, referer)
                for cid, name in ANDRO_CHANNELS]
        for f in as_completed(futs):
            res = f.result()
            if res:
                items.append(res)
                print(f"[ANDRO] {res[0]}")
    write_m3u(andro.get("output_file", "andro-panel.m3u"), "Andro-Panel", items, referer)


# ---------- JSISTEM ----------
def test_jsistem_channel(host, slug, name, referer):
    ts = int(time.time() * 1000)
    urls = [
        f"{host}/{slug}/main.m3u8?_t={ts}",
        f"{host}/{slug}/main.m3u8",
    ]
    headers = dict(HEADERS_BASE)
    if referer:
        headers["Referer"] = referer
    for url in urls:
        try:
            r = requests.get(url, headers=headers, verify=False, timeout=6)
            if r.status_code == 200 and "#EXTM3U" in r.text and "tiktokcdn" not in r.text:
                return name, url
        except Exception:
            pass
    return None


def build_jsistem(cfg):
    js = cfg.get("jsistem", {})
    if not js or not js.get("enabled", True):
        return
    host = normalize_url(js.get("stream_host", "")).rstrip("/")
    referer = normalize_url(js.get("referer", host))
    out = js.get("output_file", "jsistem-panel.m3u")
    channels = js.get("channels", [])
    if not host or not channels:
        print("[JSISTEM] host veya channels bos")
        return

    items = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = []
        for ch in channels:
            if isinstance(ch, dict):
                slug = ch.get("stream") or ch.get("slug") or ch.get("id")
                name = ch.get("title") or ch.get("name") or slug
            else:
                slug = str(ch).strip()
                name = slug
            if slug:
                futs.append(ex.submit(test_jsistem_channel, host, slug, name, referer))
        for f in as_completed(futs):
            res = f.result()
            if res:
                items.append(res)
                print(f"[JSISTEM] {res[0]}")
    write_m3u(out, js.get("group", "Jsistem-Panel"), items, referer)


# ---------- DIRECT M3U8 ----------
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
    items = []
    for ch in cfg.get("direct_m3u8_channels", []):
        name = ch.get("name", "Kanal")
        url = normalize_url(ch.get("url", ""))
        referer = normalize_url(ch.get("referer", ""))
        if url and m3u8_gecerli_mi(url, referer):
            items.append((name, url))
            print(f"[DIRECT] {name}")
    if items:
        write_m3u("direct-panel.m3u", "Ozel-Panel", items, "")


# ---------- SCAN SITES ----------
def build_scan_sites(cfg):
    for site in cfg.get("scan_sites", []):
        site_url = normalize_url(site.get("site_url", ""))
        referer = normalize_url(site.get("referer", site_url))
        group = site.get("group", "Scan-Panel")
        out = site.get("output_file", "scan-panel.m3u")
        items = []
        try:
            headers = dict(HEADERS_BASE)
            headers["Referer"] = referer
            r = requests.get(site_url, headers=headers, verify=False, timeout=10)
            if r.status_code != 200:
                print(f"[SCAN] {site_url} kod {r.status_code}")
                continue
            html = r.text
            m3u8ler = set(re.findall(r'https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*', html))
            for u in m3u8ler:
                if m3u8_gecerli_mi(u, referer):
                    items.append((f"{group} Kanal {len(items)+1}", u))
            if not items:
                print(f"[SCAN] {site_url} dogrudan m3u8 yok (JS/iframe olabilir)")
        except Exception as e:
            print(f"[SCAN HATA] {site_url}: {e}")
        if items:
            write_m3u(out, group, items, referer)


# ---------- MERGE ALL ----------
def parse_m3u_blocks(path):
    blocks = []
    current = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.rstrip("\n")
            if not s.strip() or s.strip() == "#EXTM3U":
                continue
            current.append(s)
            if s.startswith("http"):
                blocks.append((s.strip(), current))
                current = []
    return blocks


def merge_all_m3u(output="tum-kanallar.m3u"):
    candidates = sorted(
        f for f in os.listdir(".")
        if f.endswith(".m3u") and f != output and f not in OLD_BACKUPS
    )
    seen = set()
    blocks_to_write = []
    for fn in candidates:
        for url, block in parse_m3u_blocks(fn):
            if url in seen:
                continue
            seen.add(url)
            blocks_to_write.append(block)

    if not blocks_to_write:
        print("[MERGE] kanal yok")
        return

    with open(output, "w", encoding="utf-8") as out:
        out.write("#EXTM3U\n")
        for block in blocks_to_write:
            for line in block:
                out.write(line + "\n")
            out.write("\n")
    print(f"[MERGE] {output} ({len(blocks_to_write)} benzersiz kanal)")


def main():
    cfg = load_config()
    build_andro(cfg)
    build_jsistem(cfg)
    build_direct(cfg)
    build_scan_sites(cfg)
    merge_all_m3u("tum-kanallar.m3u")


if __name__ == "__main__":
    main()
