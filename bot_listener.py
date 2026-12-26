import os
import json
import time
import requests
import subprocess
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HOME_DIR = "/data/data/com.termux/files/home"
TOKEN_FILE = os.path.join(HOME_DIR, ".bot_token")
LAST_ID_FILE = os.path.join(HOME_DIR, ".last_update_id")
LOG_FILE = os.path.join(HOME_DIR, "bot_listener.log")
GUNCELLE_SH = os.path.join(HOME_DIR, "guncelle.sh")
MAC_DIR = os.path.join(HOME_DIR, "mac")
CONFIG_FILE = os.path.join(MAC_DIR, "config.json")

TOKEN = ""
CHAT_ID = ""


def log(msg):
    t = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{t}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def normalize_url(u):
    if not u or not isinstance(u, str):
        return ""
    u = u.strip()
    if not u.startswith("http://") and not u.startswith("https://"):
        u = "https://" + u
    if not u.endswith("/"):
        u = u + "/"
    return u


def load_token():
    global TOKEN, CHAT_ID
    if not os.path.exists(TOKEN_FILE):
        log("HATA: .bot_token yok")
        return False
    with open(TOKEN_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("BOT_TOKEN="):
                TOKEN = line.split("=", 1)[1].strip()
            elif line.startswith("CHAT_ID="):
                CHAT_ID = line.split("=", 1)[1].strip()
    return bool(TOKEN)


def send_message(text):
    if not TOKEN or not CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": text},
            timeout=10,
        )
    except Exception as e:
        log(f"send_message hata: {e}")


def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "andro": {
            "source_urls": [],
            "referer": "https://taraftarium-24.com/",
            "host_regex": r"https?://andro\.[a-zA-Z0-9-]+\.click",
            "fallback_hosts": [],
            "output_file": "andro-panel.m3u",
        },
        "direct_m3u8_channels": [],
        "scan_sites": [],
        "jsistem": {"enabled": False},
    }


def save_config(cfg):
    os.makedirs(MAC_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def git_config_push():
    try:
        subprocess.run(["git", "-C", MAC_DIR, "add", "config.json"], timeout=30)
        subprocess.run(
            ["git", "-C", MAC_DIR, "commit", "-m", "config.json guncellendi"],
            timeout=30, capture_output=True,
        )
        subprocess.run(
            ["git", "-C", MAC_DIR, "push", "origin", "HEAD:main"],
            timeout=60, capture_output=True,
        )
    except Exception as e:
        log(f"git config push hata: {e}")


def durum():
    lines = []
    unique = set()
    if os.path.isdir(MAC_DIR):
        for fn in sorted(os.listdir(MAC_DIR)):
            if not fn.endswith(".m3u") or fn == "tum-kanallar.m3u":
                continue
            p = os.path.join(MAC_DIR, fn)
            cnt = 0
            try:
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        s = line.strip()
                        if s.startswith("http") and ".m3u8" in s:
                            unique.add(s)
                            cnt += 1
            except Exception:
                pass
            lines.append(f"{fn}: {cnt}")
    lines.append(f"\nToplam benzersiz kanal: {len(unique)}")
    send_message("\n".join(lines) if lines else "Liste bos.")


def guncelle_calistir():
    if not os.path.exists(GUNCELLE_SH):
        send_message("HATA: guncelle.sh bulunamadi.")
        return
    try:
        r = subprocess.run([GUNCELLE_SH], capture_output=True, text=True, timeout=300)
        son = (r.stdout or "").strip().splitlines()[-3:]
        ozet = "\n".join(son) if son else "Tamamlandi."
        send_message(f"Guncelleme bitti.\n{ozet}")
    except Exception as e:
        send_message(f"Guncelleme hatasi: {e}")


def ekle_site(url):
    url = normalize_url(url)
    if not url:
        send_message("Kullanim: /ekle_site https://site.com")
        return
    cfg = load_config()
    andro = cfg.setdefault("andro", {})
    urls = andro.setdefault("source_urls", [])
    if url in urls:
        send_message("Bu site zaten listede var.")
        return
    urls.append(url)
    andro["referer"] = url
    save_config(cfg)
    git_config_push()
    send_message(f"Site eklendi: {url}\nGuncellemek icin /guncelle yaz.")


def ekle_m3u8(args):
    parts = args.split()
    if len(parts) < 2:
        send_message("Kullanim: /ekle_m3u8 KanalAdi https://.../main.m3u8 [referer]")
        return
    name = parts[0]
    url = normalize_url(parts[1])
    referer = normalize_url(parts[2]) if len(parts) >= 3 else ""

    cfg = load_config()
    chans = cfg.setdefault("direct_m3u8_channels", [])
    if any(c.get("url") == url for c in chans):
        send_message("Bu m3u8 zaten listede var.")
        return
    chans.append({"name": name, "url": url, "referer": referer, "group": "Ozel-Panel"})
    save_config(cfg)
    git_config_push()
    send_message(f"Kanal eklendi: {name}\nGuncellemek icin /guncelle yaz.")


def listele():
    cfg = load_config()
    andro_sites = cfg.get("andro", {}).get("source_urls", [])
    directs = cfg.get("direct_m3u8_channels", [])
    scans = cfg.get("scan_sites", [])

    lines = [f"Andro siteleri ({len(andro_sites)}):"]
    lines.extend(andro_sites[:10])
    if len(andro_sites) > 10:
        lines.append("...")
    lines.append(f"\nDogrudan m3u8 ({len(directs)}):")
    for d in directs[:10]:
        lines.append(f"- {d.get('name')} -> {d.get('url')}")
    if len(directs) > 10:
        lines.append("...")
    lines.append(f"\nTarama siteleri ({len(scans)}):")
    for s in scans[:10]:
        lines.append(f"- {s.get('site_url')}")
    if len(scans) > 10:
        lines.append("...")
    send_message("\n".join(lines))


def load_last_id():
    try:
        with open(LAST_ID_FILE, "r") as f:
            return int(f.read().strip())
    except Exception:
        return 0


def save_last_id(uid):
    try:
        with open(LAST_ID_FILE, "w") as f:
            f.write(str(uid))
    except Exception:
        pass


def main():
    if not load_token():
        log("Token yuklenemedi, cikiliyor.")
        return

    log("Bot dinleyici basladi.")
    last_id = load_last_id()
    if last_id == 0:
        try:
            r = requests.get(
                f"https://api.telegram.org/bot{TOKEN}/getUpdates", timeout=10
            ).json()
            if r.get("ok") and r.get("result"):
                last_id = r["result"][-1]["update_id"]
            save_last_id(last_id)
            log(f"Ilk calistirma, son update_id: {last_id}")
        except Exception as e:
            log(f"Ilk update_id alinamadi: {e}")

    while True:
        try:
            r = requests.get(
                f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                params={"offset": last_id + 1, "timeout": 30},
                timeout=40,
            ).json()

            if r.get("ok"):
                for upd in r.get("result", []):
                    last_id = upd["update_id"]
                    save_last_id(last_id)

                    msg = upd.get("message") or {}
                    chat_id = str((msg.get("chat") or {}).get("id", ""))
                    text = (msg.get("text") or "").strip()

                    if CHAT_ID and chat_id != CHAT_ID:
                        continue

                    cmd = text.split()[0].split("@")[0].lower() if text else ""

                    if cmd == "/guncelle":
                        send_message("Guncelleme baslatildi...")
                        guncelle_calistir()
                    elif cmd == "/durum":
                        durum()
                    elif cmd == "/listele":
                        listele()
                    elif cmd == "/ekle_site":
                        ekle_site(text.replace("/ekle_site", "", 1).strip())
                    elif cmd == "/ekle_m3u8":
                        ekle_m3u8(text.replace("/ekle_m3u8", "", 1).strip())
                    elif cmd in ("/yardim", "/start"):
                        send_message(
                            "Komutlar:\n"
                            "/ekle_site https://site.com\n"
                            "/ekle_m3u8 KanalAdi https://.../main.m3u8 [referer]\n"
                            "/listele\n"
                            "/guncelle\n"
                            "/durum\n"
                            "/yardim"
                        )
                    elif text:
                        send_message(f"Bilinmeyen komut: {text}\n/yardim yazabilirsin.")
        except Exception as e:
            log(f"Dongu hatasi: {e}")
            time.sleep(5)
            continue

        time.sleep(2)


if __name__ == "__main__":
    main()
