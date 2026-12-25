"""Pilote minimal de Chrome headless (protocole DevTools par tube, sans dépendance) pour les tests d'interface.

    with served(dossier) as base, Chrome() as ch:
        ch.goto(base + "/web/index.html", ready="window.st&&window.ALL")
        ch.js("renderTable(); document.querySelectorAll('tr').length")

Les tests qui l'utilisent sont ignorés si Chrome n'est pas installé.
"""
import contextlib
import functools
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANDIDATES = [
    os.environ.get("CHROME", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "", shutil.which("chromium-browser") or "",
]


def chrome_path():
    for c in CANDIDATES:
        if c and os.path.exists(c):
            return c
    return None


SLOW = float(os.environ.get("TESTS_LENTEUR") or 1)  # seuils de vitesse élargis sur une machine partagée (GitHub) ; 1 ici
need_chrome = pytest.mark.skipif(chrome_path() is None, reason="Chrome absent")


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@contextlib.contextmanager
def served(directory):
    """Serveur HTTP local (127.0.0.1, port libre) sur directory ; renvoie l'adresse de base."""
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=directory))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()


class Chrome:
    def __init__(self, width=1280, height=900):
        self.size = (width, height)

    def __enter__(self):
        exe = chrome_path()
        if not exe:
            pytest.skip("Chrome absent")
        self.tmp = tempfile.mkdtemp(prefix="chrome-test-")
        r1, w1 = os.pipe()   # nous -> Chrome (fd 3 côté Chrome)
        r2, w2 = os.pipe()   # Chrome -> nous (fd 4 côté Chrome)

        def child():
            os.dup2(r1, 3)
            os.dup2(w2, 4)
        self.proc = subprocess.Popen(
            [exe, "--headless=new", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check",
             "--disable-gpu", "--disable-extensions", "--mute-audio", "--lang=fr-FR", "--accept-lang=fr-FR,fr", f"--user-data-dir={self.tmp}",
             f"--window-size={self.size[0]},{self.size[1]}", *(("--no-sandbox", "--disable-dev-shm-usage") if os.environ.get("CI") else ()), "about:blank"],
            preexec_fn=child, close_fds=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(r1)
        os.close(w2)
        self.wfd, self.rfd = w1, r2
        self.buf, self.seq, self.pending, self.events = b"", 0, {}, []
        self.lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        tid = self.send("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.sid = self.send("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
        for m in ("Page.enable", "Runtime.enable"):
            self.cmd(m)
        self.viewport(*self.size)
        return self

    def __exit__(self, *a):
        try:
            self.send("Browser.close", timeout=5)
        except Exception:
            pass
        try:
            self.proc.wait(5)
        except Exception:
            self.proc.kill()
        for fd in (self.wfd, self.rfd):
            try:
                os.close(fd)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- protocole
    def _read(self):
        while True:
            try:
                chunk = os.read(self.rfd, 1 << 16)
            except OSError:
                return
            if not chunk:
                return
            self.buf += chunk
            while b"\0" in self.buf:
                raw, self.buf = self.buf.split(b"\0", 1)
                msg = json.loads(raw)
                if "id" in msg:
                    with self.lock:
                        slot = self.pending.get(msg["id"])
                    if slot is not None:
                        slot.append(msg)
                else:
                    self.events.append(msg)

    def send(self, method, params=None, session=None, timeout=60):
        with self.lock:
            self.seq += 1
            i = self.seq
            slot = self.pending[i] = []
        msg = {"id": i, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        os.write(self.wfd, json.dumps(msg).encode() + b"\0")
        end = time.time() + timeout
        while not slot:
            if time.time() > end:
                raise TimeoutError(method)
            time.sleep(0.005)
        with self.lock:
            self.pending.pop(i, None)
        r = slot[0]
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r.get("result", {})

    def cmd(self, method, params=None, timeout=60):
        return self.send(method, params, self.sid, timeout)

    # ---- aides
    def js(self, expr, timeout=60):
        """Évalue expr (promesses attendues) et renvoie sa valeur JSON."""
        r = self.cmd("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True,
                                          "userGesture": True}, timeout)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError((d.get("exception") or {}).get("description") or d.get("text"))
        return r["result"].get("value")

    def wait(self, cond, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.js(f"!!({cond})"):
                    return True
            except RuntimeError:
                pass
            time.sleep(0.1)
        raise TimeoutError(cond)

    def goto(self, url, ready="document.readyState==='complete'", timeout=60):
        self.cmd("Page.navigate", {"url": url})
        time.sleep(0.2)
        self.wait(ready, timeout)

    def viewport(self, w, h, mobile=False):
        self.cmd("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})

    def key(self, key, shift=False):
        codes = {"Tab": 9, "Enter": 13, "Escape": 27, " ": 32, "/": 191, "ArrowUp": 38, "ArrowDown": 40, "ArrowLeft": 37, "ArrowRight": 39, "Home": 36, "End": 35}
        names = {" ": "Space", "/": "Slash"}
        base = {"key": key, "code": names.get(key, key), "windowsVirtualKeyCode": codes[key],
                "modifiers": 8 if shift else 0}
        if key in ("Enter", " ", "/"):
            base["text"] = {"Enter": "\r"}.get(key, key)
        self.cmd("Input.dispatchKeyEvent", {"type": "keyDown", **base})
        self.cmd("Input.dispatchKeyEvent", {"type": "keyUp", **{k: v for k, v in base.items() if k != "text"}})
