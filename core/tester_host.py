#!/usr/bin/env python3
"""Kraken 2.0 experimental 14.10+ FULL-HEN host (local DNS + HTTPS + beacon relay).

Run on a PC on the same LAN as the tester PS5:
    sudo python3 tester_host.py --ip <PC_LAN_IP>

Every beacon/log from the experimental Galberik 2.0 page is saved locally to
beacons.jsonl and relayed to the Kraken calibration collector configured in
relay_config.json (or --relay-url).
"""
from __future__ import annotations
import argparse
import functools
import http.server
import ipaddress
import json
import lzma
import os
import pathlib
import re
import socket
import ssl
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
DOCROOT = ROOT / "document"
if not (DOCROOT / "en" / "ps5" / "experimental.html").is_file():
    _repo_docroot = ROOT.parent.parent / "document"
    if (_repo_docroot / "en" / "ps5" / "experimental.html").is_file():
        DOCROOT = _repo_docroot
CERT = ROOT / "certs" / "localhost.pem"
if not CERT.is_file():
    _repo_cert = ROOT.parent.parent / "certs" / "localhost.pem"
    if _repo_cert.is_file():
        CERT = _repo_cert
CONF = ROOT / "relay_config.json"
MANUALS = "manuals.playstation.net"
CUSTOM_FULL_HEN_BUILD = True
HEN_DEFAULT = ROOT / "artifacts" / "aniketoshen-1400" / "bootstrapper.elf"
KSTUFF_DEFAULT = ROOT / "artifacts" / "kstuff" / "kstuff-ng-14.00-notf-fpkgp2-p3.elf"
NEXHEN_SERVICE_PORTS = (2121, 3232)
ANIKETOSHEN_SERVICE_PORTS = (5055, 9048)


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_relay_url(cli_value):
    if cli_value:
        return cli_value.rstrip("/")
    try:
        data = json.loads(CONF.read_text(encoding="utf-8"))
        return str(data.get("collector_url", "")).rstrip("/")
    except Exception:
        return ""


UPDATE_RAW = "https://raw.githubusercontent.com/MotoSquid/PS5-Kraken-Jailbreak/testing/"
UPDATE_FILES = [
    ("Tester/experimental-14.10/tester_host.py", "tester_host.py"),
    ("Tester/experimental-14.10/relay_config.json", "relay_config.json"),
    ("document/en/ps5/experimental.html", "document/en/ps5/experimental.html"),
    ("document/en/ps5/index.html", "document/en/ps5/index.html"),
    ("document/en/ps5/src/core.js", "document/en/ps5/src/core.js"),
    ("document/en/ps5/src/telemetry.js", "document/en/ps5/src/telemetry.js"),
    ("document/en/ps5/src/main.js", "document/en/ps5/src/main.js"),
    ("document/en/ps5/src/chain/notify.js", "document/en/ps5/src/chain/notify.js"),
    ("document/en/ps5/src/chain/rop.js", "document/en/ps5/src/chain/rop.js"),
    ("document/en/ps5/src/chain/profiles.js", "document/en/ps5/src/chain/profiles.js"),
    ("document/en/ps5/src/chain/heap.js", "document/en/ps5/src/chain/heap.js"),
    ("document/en/ps5/src/chain/fake.js", "document/en/ps5/src/chain/fake.js"),
    ("document/en/ps5/src/chain/calibrate.js", "document/en/ps5/src/chain/calibrate.js"),
    ("document/en/ps5/src/chain/engine.js", "document/en/ps5/src/chain/engine.js"),
    ("document/en/ps5/src/poc/payload.probe757.js", "document/en/ps5/src/poc/payload.probe757.js"),
    ("document/en/ps5/src/poc/payload.probe1410.js", "document/en/ps5/src/poc/payload.probe1410.js"),
    ("document/en/ps5/src/poc/payload.probe1440.js", "document/en/ps5/src/poc/payload.probe1440.js"),
    ("document/en/ps5/src/poc/payload.probe1442.js", "document/en/ps5/src/poc/payload.probe1442.js"),
    ("document/en/ps5/src/poc/probe757_payload.elf", "document/en/ps5/src/poc/probe757_payload.elf"),
    ("document/en/ps5/src/chain1420/engine.js", "document/en/ps5/src/chain1420/engine.js"),
    ("document/en/ps5/src/chain1420/firmware/offsets/14.20.js", "document/en/ps5/src/chain1420/firmware/offsets/14.20.js"),
    ("document/en/ps5/src/chain1420/firmware/calibration/14.20.js", "document/en/ps5/src/chain1420/firmware/calibration/14.20.js"),
    ("document/en/ps5/src/chain1420/firmware/impl.js", "document/en/ps5/src/chain1420/firmware/impl.js"),
    ("document/en/ps5/src/chain1420/webkit/arw.js", "document/en/ps5/src/chain1420/webkit/arw.js"),
    ("document/en/ps5/src/chain1420/webkit/fontranges-entry.js", "document/en/ps5/src/chain1420/webkit/fontranges-entry.js"),
    ("document/en/ps5/src/chain1420/native/boot.fast.js", "document/en/ps5/src/chain1420/native/boot.fast.js"),
    ("document/en/ps5/src/chain1420/native/rop.js", "document/en/ps5/src/chain1420/native/rop.js"),
    ("document/en/ps5/src/chain1420/native/call.js", "document/en/ps5/src/chain1420/native/call.js"),
    ("document/en/ps5/src/chain1420/native/arena.js", "document/en/ps5/src/chain1420/native/arena.js"),
    ("document/en/ps5/src/chain1420/userland.js", "document/en/ps5/src/chain1420/userland.js"),
    ("document/en/ps5/src/chain1420/elfldr.elf", "document/en/ps5/src/chain1420/elfldr.elf"),
    ("document/en/ps5/src/chain_elnino/LICENSE", "document/en/ps5/src/chain_elnino/LICENSE"),
    ("document/en/ps5/src/chain_elnino/README.md", "document/en/ps5/src/chain_elnino/README.md"),
    ("document/en/ps5/src/chain_elnino/elfldr.elf", "document/en/ps5/src/chain_elnino/elfldr.elf"),
    ("document/en/ps5/src/chain_elnino/engine.js", "document/en/ps5/src/chain_elnino/engine.js"),
    ("document/en/ps5/src/chain_elnino/firmware/calibration/14.20.js", "document/en/ps5/src/chain_elnino/firmware/calibration/14.20.js"),
    ("document/en/ps5/src/chain_elnino/firmware/calibration/14.22.js", "document/en/ps5/src/chain_elnino/firmware/calibration/14.22.js"),
    ("document/en/ps5/src/chain_elnino/firmware/calibration/14.23.js", "document/en/ps5/src/chain_elnino/firmware/calibration/14.23.js"),
    ("document/en/ps5/src/chain_elnino/firmware/calibration/14.40.js", "document/en/ps5/src/chain_elnino/firmware/calibration/14.40.js"),
    ("document/en/ps5/src/chain_elnino/firmware/calibration/14.42.js", "document/en/ps5/src/chain_elnino/firmware/calibration/14.42.js"),
    ("document/en/ps5/src/chain_elnino/firmware/impl.js", "document/en/ps5/src/chain_elnino/firmware/impl.js"),
    ("document/en/ps5/src/chain_elnino/firmware/offsets/14.20.js", "document/en/ps5/src/chain_elnino/firmware/offsets/14.20.js"),
    ("document/en/ps5/src/chain_elnino/firmware/offsets/14.22.js", "document/en/ps5/src/chain_elnino/firmware/offsets/14.22.js"),
    ("document/en/ps5/src/chain_elnino/firmware/offsets/14.23.js", "document/en/ps5/src/chain_elnino/firmware/offsets/14.23.js"),
    ("document/en/ps5/src/chain_elnino/firmware/offsets/14.40.js", "document/en/ps5/src/chain_elnino/firmware/offsets/14.40.js"),
    ("document/en/ps5/src/chain_elnino/firmware/offsets/14.42.js", "document/en/ps5/src/chain_elnino/firmware/offsets/14.42.js"),
    ("document/en/ps5/src/chain_elnino/firmware/supported.js", "document/en/ps5/src/chain_elnino/firmware/supported.js"),
    ("document/en/ps5/src/chain_elnino/native/arena.js", "document/en/ps5/src/chain_elnino/native/arena.js"),
    ("document/en/ps5/src/chain_elnino/native/boot.fast.js", "document/en/ps5/src/chain_elnino/native/boot.fast.js"),
    ("document/en/ps5/src/chain_elnino/native/call.js", "document/en/ps5/src/chain_elnino/native/call.js"),
    ("document/en/ps5/src/chain_elnino/native/rop.js", "document/en/ps5/src/chain_elnino/native/rop.js"),
    ("document/en/ps5/src/chain_elnino/userland.js", "document/en/ps5/src/chain_elnino/userland.js"),
    ("document/en/ps5/src/chain_elnino/webkit/arw.js", "document/en/ps5/src/chain_elnino/webkit/arw.js"),
    ("document/en/ps5/src/chain_elnino/webkit/fontranges-entry.js", "document/en/ps5/src/chain_elnino/webkit/fontranges-entry.js"),
]


def refresh_from_github(root, timeout=3.0):
    """Pull latest page/chain/probe/relay/host files from repo testing; keep bundle on failure."""
    root = pathlib.Path(root)
    if not (root / "document" / "en" / "ps5" / "experimental.html").is_file():
        return 0
    ctx = ssl._create_unverified_context()

    def fetch(item):
        remote, local = item
        try:
            req = urllib.request.Request(UPDATE_RAW + remote, headers={"User-Agent": "kraken-tester"})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                data = resp.read()
            if local == "relay_config.json":
                conf = json.loads(data.decode("utf-8"))
                if not conf.get("collector_url"):
                    return 0
            dest = root / local
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.is_file() and dest.read_bytes() == data:
                return 0
            tmp = dest.with_name(dest.name + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, dest)
            return 1
        except Exception:
            return 0

    try:
        with ThreadPoolExecutor(max_workers=6) as ex:
            return sum(ex.map(fetch, UPDATE_FILES))
    except Exception:
        return 0


def port_open(host, port, timeout=0.5):
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        sock.close()
        return True
    except OSError:
        return False


def wait_port(host, port, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if port_open(host, port, 0.3):
            return True
        time.sleep(0.2)
    return port_open(host, port, 0.3)


def wait_any_port(host, ports, seconds):
    end = time.time() + seconds
    while time.time() < end:
        for port in ports:
            if port_open(host, port, 0.25):
                return [port]
        time.sleep(0.2)
    return []


def payload_service_ports(path):
    name = os.path.basename(str(path)).lower()
    if "nexhen" in name:
        return NEXHEN_SERVICE_PORTS
    return ANIKETOSHEN_SERVICE_PORTS


def resolve_bootstrapper(path):
    path = str(path)
    if os.path.isfile(path):
        return path
    archive = path + ".lzma"
    if os.path.isfile(archive):
        tmp = path + ".tmp"
        print("[HEN] unpacking bundled bootstrapper (%s -> %s)..." %
              (os.path.basename(archive), os.path.basename(path)), flush=True)
        with lzma.open(archive, "rb") as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst)
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o755)
        except OSError:
            pass
        print("[HEN] bootstrapper ready: %s" % path, flush=True)
    return path


def send_kstuff_to_9021(ps5_ip, path):
    with open(path, "rb") as fp:
        data = fp.read()
    print("[HEN] sending P3 kstuff %s (%d bytes) to %s:9021" %
          (os.path.basename(path), len(data), ps5_ip), flush=True)
    sock = socket.create_connection((ps5_ip, 9021), timeout=10)
    # A 2 MB P3 ELF can take more than 0.5 s to push to a busy PS5; the old
    # 0.5 s timeout made sendall() abort with "timed out" right after the
    # Guide closed. Allow 10 s to send, then use short reads for kstuff logs.
    sock.settimeout(10.0)
    t0 = time.time()
    sock.sendall(data)
    sent_s = time.time() - t0
    print("[HEN] kstuff sent in %.2fs; waiting for installation" % sent_s, flush=True)
    sock.settimeout(0.5)
    deadline = time.time() + 12.0
    buf = b""
    ok = False
    closed = False
    while time.time() < deadline:
        try:
            chunk = sock.recv(4096)
            if not chunk:
                closed = True
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                txt = line.decode("utf-8", "replace").strip()
                if txt:
                    print("[HEN][KSTUFF] " + txt, flush=True)
                    if ("FPKG patch installed successfully" in txt or
                            "already loaded" in txt or
                            "Prosp" in txt and "success" in txt):
                        ok = True
            if ok:
                break
        except socket.timeout:
            continue
    sock.close()
    if not ok and not closed:
        print("[HEN] no kstuff completion marker before deadline; continuing", flush=True)
    time.sleep(1.0)


class Led:
    """Best-effort client for the ps5jb-led daemon (no-op when absent)."""
    def __init__(self, path=None):
        self.path = path or os.environ.get("PS5JB_LED_SOCKET", "/run/ps5jb-led.sock")

    def send(self, event):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            try:
                sock.sendto(str(event).encode("ascii"), self.path)
            finally:
                sock.close()
        except OSError as exc:
            print("[LED] send %s failed: %s" % (event, exc), flush=True)


class State:
    def __init__(self, relay_url, hen_path=None, kstuff_path=None):
        self.relay_url = relay_url
        self.lock = threading.Lock()
        self.log_path = ROOT / "beacons.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.hen_path = str(hen_path or HEN_DEFAULT)
        self.kstuff_path = str(kstuff_path or KSTUFF_DEFAULT)
        self.ps5_ip = ""
        self.last_guide_seen = 0.0
        self.guide_closed = threading.Event()
        self.hen_lock = threading.Lock()
        self.hen_started = False
        self.led = Led()
        self.led_lock = threading.Lock()
        self.exploit_state = "idle"

    def on_beacon(self, tag, data, ip, sid=""):
        rec = {"ts": utc_now(), "ip": ip, "tag": tag, "data": data}
        if sid:
            rec["sid"] = sid
        with self.lock:
            with self.log_path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(rec, separators=(",", ":")) + "\n")
        print("[beacon] %s %s %s" % (ip, tag, data[:300]), flush=True)
        if self.relay_url:
            threading.Thread(target=self._relay, args=(tag, data, sid), daemon=True).start()

    def led_page_started(self):
        with self.led_lock:
            self.exploit_state = "running"
            self.led.send("start")

    def led_page_result(self, ok):
        with self.led_lock:
            self.exploit_state = "done"
            self.led.send("success" if ok else "failure")

    def led_page_closed(self):
        with self.led_lock:
            if self.exploit_state == "running":
                self.exploit_state = "done"
                self.led.send("failure")

    def note_guide(self, ip):
        if ip and not ip.startswith("127."):
            self.ps5_ip = ip
        self.last_guide_seen = time.time()

    def note_guide_closed(self):
        self.guide_closed.set()

    def request_hen(self, ip):
        with self.hen_lock:
            if self.hen_started:
                print("[HEN] request ignored: HEN load already pending/running.", flush=True)
                return
            self.hen_started = True
            if ip:
                self.ps5_ip = ip
            self.guide_closed.clear()
        threading.Thread(target=self._hen_worker, daemon=True).start()

    def _hen_worker(self):
        try:
            # Prepare the bootstrapper before waiting for the Guide to close:
            # unpacking a compressed HEN can take several seconds, and the PS5
            # socksrv may close shortly after the Guide closes.
            try:
                self.hen_path = str(resolve_bootstrapper(self.hen_path))
            except Exception as exc:
                print("[HEN] bootstrapper prepare failed: %s" % exc, flush=True)
                return
            ps5 = self.ps5_ip
            print("[HEN] request received; waiting for User's Guide to close...", flush=True)
            if not ps5:
                print("[HEN] no PS5 IP known; aborting.", flush=True)
                return
            deadline = time.time() + 45
            while time.time() < deadline:
                if self.guide_closed.is_set():
                    break
                if self.last_guide_seen and (time.time() - self.last_guide_seen) >= 4.5:
                    break
                time.sleep(0.25)
            else:
                print("[HEN] User's Guide did not close in 45s; HEN not sent.", flush=True)
                return
            print("[HEN] User's Guide closed; waiting for socksrv on TCP 9021...", flush=True)
            if not wait_port(ps5, 9021, 20):
                print("[HEN] TCP 9021 is not open. The 2.0 chain may not have left socksrv running.", flush=True)
                return
            existing = [p for p in NEXHEN_SERVICE_PORTS + ANIKETOSHEN_SERVICE_PORTS
                        if port_open(ps5, p, 0.25)]
            if existing:
                print("[HEN] HEN already running (ports %s open)." %
                      ", ".join(str(p) for p in existing), flush=True)
                return
            hen_path = self.hen_path
            if not os.path.isfile(hen_path):
                print("[HEN] bootstrapper missing: %s" % hen_path, flush=True)
                return
            if not os.path.isfile(self.kstuff_path):
                print("[HEN] P3 kstuff file missing: %s" % self.kstuff_path, flush=True)
                return
            # P3 kstuff must be resident before the HEN bootstrapper.
            send_kstuff_to_9021(ps5, self.kstuff_path)
            with open(hen_path, "rb") as fp:
                data = fp.read()
            print("[HEN] sending %s (%d bytes) to %s:9021" %
                  (os.path.basename(hen_path), len(data), ps5), flush=True)
            target_ports = payload_service_ports(hen_path)
            sock = socket.create_connection((ps5, 9021), timeout=10)
            # The uncompressed HEN is ~43 MB. Over the OpenStick's Wi-Fi this
            # can take well over 60 s; the old timeout aborted mid-transfer.
            sock.settimeout(300)
            t0 = time.time()
            sock.sendall(data)
            sent_s = time.time() - t0
            print("[HEN] bootstrapper sent in %.2fs; reading boot logs..." % sent_s, flush=True)
            sock.settimeout(1.0)
            deadline = time.time() + 100
            buf = b""
            while time.time() < deadline:
                try:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        txt = line.decode("utf-8", "replace").strip()
                        if txt:
                            print("[HEN] " + txt, flush=True)
                except socket.timeout:
                    continue
            sock.close()
            live = wait_any_port(ps5, target_ports, 30)
            if live:
                print("[HEN] HEN_LIVE (TCP %s open)" % ", ".join(str(p) for p in live), flush=True)
            else:
                print("[HEN] sent but HEN service ports did not open (%s)" %
                      "/".join(str(p) for p in target_ports), flush=True)
        except Exception as exc:
            print("[HEN] failed: %s" % exc, flush=True)
        finally:
            with self.hen_lock:
                self.hen_started = False

    def _relay(self, tag, data, sid=""):
        url = self.relay_url + "/beacon/" + urllib.parse.quote(str(tag), safe="")
        if sid:
            url += "?sid=" + urllib.parse.quote(str(sid), safe="")
        ctx = ssl._create_unverified_context() if url.startswith("https://") else None
        last_exc = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, data=str(data).encode("utf-8"), method="POST")
                req.add_header("Content-Type", "text/plain")
                with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
                    resp.read(1)
                return
            except Exception as exc:
                last_exc = exc
                if attempt < 3:
                    time.sleep(0.5 * (attempt + 1))
        print("[relay] error %s: %s" % (tag, last_exc), flush=True)


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()
    def log_request(self, code="-", size="-"):
        if not self.path.startswith("/beacon/"):
            print("[http] %s %s %s" % (self.command, self.path, code), flush=True)
    def do_GET(self):
        path = re.sub(r"^/document/\w{2}/ps5", "/document/en/ps5", urllib.parse.urlsplit(self.path).path)
        if path in ("/", "/document/en/ps5/", "/document/en/ps5/index.html", "/document/en/ps5/experimental.html"):
            ua = self.headers.get("User-Agent", "")
            full_14 = "PlayStation 5/14.00" in ua
            if full_14 and (DOCROOT / "en" / "ps5" / "index.html").is_file():
                # 14.00 already validated on the full Inkjet page; the tiny page's
                # heap layout is different and stalls during fresh-round GC.
                html_path = DOCROOT / "en" / "ps5" / "index.html"
            else:
                html_path = DOCROOT / "en" / "ps5" / "experimental.html"
                if not html_path.is_file():
                    html_path = DOCROOT / "en" / "ps5" / "index.html"
            body = html_path.read_bytes()
            if full_14:
                cfg = (b"<script>window.KRAKEN_ENGINE='galberik';window.KRAKEN_EXPERIMENTAL=true;"
                       b"window.HEN_AUTO_LOAD=false;window.AUTO_JAILBREAK=true;"
                       b"window.POC_SCRIPT='payload.probe757.js';</script>\n")
                body = body.replace(b"</head>", cfg + b"</head>", 1)
            try:
                self.server.state.led_page_started()
            except Exception:
                pass
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/notice":
            try:
                self.server.state.note_guide(self.client_address[0])
            except Exception:
                pass
            fw = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("fw") or [""])[0]
            relay = getattr(self.server.state, "relay_url", "")
            out = {"message": "", "fw": "", "updated": ""}
            if relay:
                try:
                    ctx = ssl._create_unverified_context() if relay.startswith("https://") else None
                    url = relay + "/notice?fw=" + urllib.parse.quote(str(fw), safe="")
                    build = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("build") or [""])[0]
                    if build:
                        url += "&build=" + urllib.parse.quote(str(build), safe="")
                    req = urllib.request.Request(url, headers={"User-Agent": "kraken-tester"})
                    with urllib.request.urlopen(req, timeout=2, context=ctx) as resp:
                        out = json.loads(resp.read(2048).decode("utf-8", "replace") or "{}")
                except Exception:
                    pass
            body = json.dumps(out).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/src/") or path.startswith("/assets/"):
            self.path = "/en/ps5" + path
            return super().do_GET()
        if path.startswith("/document/en/ps5/"):
            self.path = "/en/ps5/" + path[len("/document/en/ps5/"):]
            return super().do_GET()
        self.send_error(404)
    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        if path.startswith("/beacon/"):
            tag = path[len("/beacon/"):]
            sid = (urllib.parse.parse_qs(parsed.query).get("sid") or [""])[0]
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                n = 0
            data = self.rfile.read(n).decode("utf-8", "replace")
            state = self.server.state
            try:
                if tag == "EXP_UI":
                    m = re.search(r"(?:^|\|)result=(yes|no)(?:\||$)", data)
                    if m:
                        state.led_page_result(m.group(1) == "yes")
                if tag == "HEN_LOAD":
                    state.request_hen(self.client_address[0])
                elif tag in ("GUIDE_CLOSED", "EXP_PAGEHIDE"):
                    state.note_guide_closed()
                    state.led_page_closed()
            except Exception as exc:
                print("[HEN] beacon handler error: %s" % exc, flush=True)
            state.on_beacon(tag, data, self.client_address[0], sid)
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class Dns:
    def __init__(self, ip, port):
        self.ip = ip
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("0.0.0.0", port))
        self.sock.settimeout(0.5)
        self.running = True
    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
    def stop(self):
        self.running = False
        try: self.sock.close()
        except OSError: pass
    def run(self):
        while self.running:
            try:
                data, addr = self.sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                break
            if len(data) < 12:
                continue
            off = 12
            labels = []
            try:
                while off < len(data):
                    ln = data[off]; off += 1
                    if ln == 0: break
                    labels.append(data[off:off+ln].decode("ascii", "replace")); off += ln
                if off + 4 > len(data): continue
                qtype = int.from_bytes(data[off:off+2], "big")
            except Exception:
                continue
            qname = ".".join(labels).lower()
            if qname == MANUALS or qname.endswith("." + MANUALS):
                if qtype == 1:
                    flags = 0x8180
                    q = data[12:off+4]
                    ans = b"\xc0\x0c" + (1).to_bytes(2,"big") + (1).to_bytes(2,"big") + (60).to_bytes(4,"big") + (4).to_bytes(2,"big") + socket.inet_aton(self.ip)
                    reply = data[:2] + flags.to_bytes(2,"big") + (1).to_bytes(2,"big") + (1).to_bytes(2,"big") + (0).to_bytes(2,"big") + (0).to_bytes(2,"big") + q + ans
                else:
                    reply = data[:2] + (0x8180).to_bytes(2,"big") + (1).to_bytes(2,"big") + (0).to_bytes(2,"big") * 3 + data[12:off+4]
                self.sock.sendto(reply, addr)


def try_firewall(dns_port, https_port):
    """Best-effort automatic firewall allowance for the one-click package."""
    try:
        if os.name == "nt":
            for name, proto, port in (("Kraken Tester DNS", "UDP", dns_port), ("Kraken Tester HTTPS", "TCP", https_port)):
                subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule",
                                "name=" + name, "dir=in", "action=allow",
                                "protocol=" + proto, "localport=" + str(port)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
            return "Windows firewall rule attempted"
        if shutil.which("ufw") and os.geteuid() == 0:
            subprocess.run(["ufw", "allow", f"{dns_port}/udp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
            subprocess.run(["ufw", "allow", f"{https_port}/tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
            return "ufw allow attempted"
    except Exception:
        pass
    return "manual firewall allow if prompted"


def main():
    ap = argparse.ArgumentParser(description="Kraken 2.0 full-HEN experimental host")
    ap.add_argument("--ip", default="")
    ap.add_argument("--https-port", type=int, default=443)
    ap.add_argument("--dns-port", type=int, default=53)
    ap.add_argument("--relay-url", default="")
    ap.add_argument("--no-dns", action="store_true")
    ap.add_argument("--auto", action="store_true", help="one-click mode: auto-detect LAN IP and try firewall setup")
    ap.add_argument("--no-update", action="store_true", help="skip fetching latest page/chain/probe files from GitHub testing")
    ap.add_argument("--hen", default=str(HEN_DEFAULT), help="HEN bootstrapper (.elf or bundled .elf.lzma)")
    ap.add_argument("--kstuff", default=str(KSTUFF_DEFAULT), help="P3 kstuff ELF sent before the HEN")
    args = ap.parse_args()
    ip = args.ip
    if not ip:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try: s.connect(("1.1.1.1", 80)); ip = s.getsockname()[0]
        except OSError: ip = ""
        finally: s.close()
    if not ip:
        print("ERROR: pass --ip <PC_LAN_IP>", file=sys.stderr); return 1
    try: ipaddress.IPv4Address(ip)
    except ValueError:
        print("ERROR: --ip must be IPv4", file=sys.stderr); return 1
    if CUSTOM_FULL_HEN_BUILD:
        if not args.no_update:
            print("[update] disabled in this custom full-HEN build; using bundled files", flush=True)
    elif not args.no_update:
        changed = refresh_from_github(ROOT)
        if changed:
            print("[update] refreshed %d page/chain/probe file(s) from GitHub testing" % changed, flush=True)
    relay = load_relay_url(args.relay_url)
    state = State(relay, args.hen, args.kstuff)
    fw_note = try_firewall(args.dns_port, args.https_port) if args.auto else "manual if prompted"
    try:
        handler = functools.partial(Handler, directory=str(DOCROOT))
        srv = Server(("0.0.0.0", args.https_port), handler)
    except OSError as exc:
        print("\nERROR: cannot bind TCP port %d (%s). Close anything using port 443 or run as Administrator/root." % (args.https_port, exc), file=sys.stderr)
        return 1
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=str(CERT))
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    except Exception as exc:
        print("\nERROR: TLS setup failed: %s" % exc, file=sys.stderr)
        return 1
    srv.state = state
    dns = None
    if not args.no_dns:
        try:
            dns = Dns(ip, args.dns_port)
            dns.start()
        except OSError as exc:
            print("\nERROR: cannot bind UDP port %d (%s). Close anything using port 53 or run as Administrator/root." % (args.dns_port, exc), file=sys.stderr)
            return 1
    print("\n============================================================")
    print("  KRAKEN 2.0 EXPERIMENTAL — FULL HEN BUILD")
    print("============================================================")
    print("  SET YOUR PS5 PRIMARY DNS TO:   %s" % ip)
    print("  Secondary DNS:                 0.0.0.0 (or blank)")
    print("============================================================")
    print("  Then open User's Guide on the PS5.")
    print("  The page shows a big YES or NO. After YES, press Load HEN.")
    print("  The page will close; the host then sends P3 kstuff + HEN to 9021.")
    print("  HEN file: %s" % os.path.basename(state.hen_path))
    print("============================================================")
    print("PC LAN IP       : %s" % ip)
    print("HTTPS           : https://%s:%d/" % (ip, args.https_port))
    print("Collector relay : %s" % (relay or "(not configured; local beacons.jsonl only)"))
    print("Local capture   : %s" % state.log_path)
    print("Firewall        : %s" % fw_note)
    print("\nKeep this window open until the test finishes. Press Ctrl-C to stop.\n", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if dns: dns.stop()
        srv.server_close()
    return 0

if __name__ == "__main__":
    sys.exit(main())
