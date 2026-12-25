"""Faux Supabase local (comptes et table profiles) pour les tests d'interface : aucune requête ne sort de cette machine.

Sert aussi le site construit (web/), avec l'adresse du faux service à la place de la vraie. Se comporte comme le vrai :
jeton de renouvellement à usage unique, clés JSON réordonnées (jsonb), colonnes facultatives, écriture conditionnelle.
"""
import contextlib
import http.server
import json
import os
import threading
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


class Supa:
    def __init__(self):
        self.lock = threading.RLock()
        self.users = {"u1": {"id": "u1", "email": "un@example.org", "pw": "Mot-de-passe-1"},
                      "u2": {"id": "u2", "email": "deux@example.org", "pw": "Mot-de-passe-2"}}
        self.rows, self.access, self.refresh = {}, {}, {}
        self.n, self.log, self.down, self.fail, self.missing = 0, [], False, None, set()
        self.captcha, self.barrier, self.push = None, None, []

    def session(self, uid, exp=3600):
        with self.lock:
            self.n += 1
            a, r = f"AT{self.n}", f"RT{self.n}"
            self.access[a], self.refresh[r] = (uid, time.time() + exp), uid
        u = self.users[uid]
        return {"access_token": a, "refresh_token": r, "expires_in": exp, "expires_at": int(time.time()) + exp,
                "user": {"id": u["id"], "email": u["email"]}}

    def calls(self, method=None, path=None):
        return [x for x in self.log if (not method or x["m"] == method) and (not path or path in x["p"])]


def _handler(S, conf):
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=WEB, **k)

        def log_message(self, *a):
            pass

        def out(self, code, obj=None):
            b = b"" if obj is None else json.dumps(obj, sort_keys=True).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def api(self, method):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"null") if n else None
            with S.lock:
                S.log.append({"m": method, "p": u.path, "q": q, "b": body})
            if S.down:
                self.close_connection = True
                self.connection.close()
                return None
            if S.fail:
                return self.out(S.fail, {"message": "panne"})
            if u.path == "/auth/v1/token":
                if q.get("grant_type") == "refresh_token":
                    with S.lock:
                        uid = S.refresh.pop(body["refresh_token"], None)
                    if not uid:
                        return self.out(400, {"code": 400, "error_code": "refresh_token_not_found", "msg": "Invalid Refresh Token: Refresh Token Not Found"})
                    return self.out(200, S.session(uid))
                if S.captcha and (body.get("gotrue_meta_security") or {}).get("captcha_token") != S.captcha:
                    return self.out(400, {"error_code": "captcha_failed", "msg": "captcha protection: request disallowed"})
                for x in S.users.values():
                    if x["email"] == body["email"] and x["pw"] == body["password"]:
                        return self.out(200, S.session(x["id"]))
                return self.out(400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"})
            uid, exp = S.access.get((self.headers.get("Authorization") or "")[7:], (None, 0))
            if not uid or exp < time.time():
                return self.out(401, {"code": "PGRST301", "message": "JWT expired"})
            if u.path == "/auth/v1/user":
                if method == "PUT":
                    S.users[uid]["pw"] = body["password"]
                return self.out(200, {"id": uid, "email": S.users[uid]["email"]})
            if u.path == "/auth/v1/logout":
                return self.out(204)
            if u.path == "/rest/v1/rpc/delete_my_account":  # comme la cascade de la base : la ligne et les abonnements partent avec le compte
                with S.lock:
                    S.rows.pop(uid, None)
                    S.users.pop(uid)
                    S.push = [x for x in S.push if x["user_id"] != uid]
                    S.access = {k: v for k, v in S.access.items() if v[0] != uid}
                return self.out(204)
            if u.path == "/rest/v1/push_subs" and method == "GET":
                return self.out(200, [{k: x[k] for k in q["select"].split(",")} for x in S.push if x["user_id"] == uid])
            if u.path != "/rest/v1/profiles":
                return self.out(200, [])
            cols = [c for c in (q.get("select") or "").split(",") if c and c != "*"]
            for c in [*cols, *(body or {})]:
                if c in S.missing:
                    return self.out(400, {"code": "42703", "message": f"column profiles.{c} does not exist"})
            prefer = self.headers.get("Prefer") or ""
            view = lambda r: {c: r.get(c) for c in cols} if cols else dict(r)
            ok = lambda r: all(v == "eq." + str(r.get(k)) for k, v in q.items() if k not in ("select", "on_conflict"))
            if method == "GET":
                with S.lock:
                    rows = [view(json.loads(json.dumps(r))) for r in S.rows.values() if r["user_id"] == uid and ok(r)]
                if S.barrier:  # les deux appareils lisent avant que l'un des deux écrive
                    try:
                        S.barrier.wait(4)
                    except threading.BrokenBarrierError:
                        pass
                return self.out(200, rows)
            new = json.loads(json.dumps(body, sort_keys=True))
            with S.lock:
                old = S.rows.get(uid)
                if method == "PATCH":
                    if not old or not ok(old):
                        return self.out(200, [])
                    old.update(new)
                elif old is None:
                    S.rows[uid] = old = {"watchlist": [], "visits": {}, "portfolio": {}, "alerts": {}, "saved": {}, "lang": None, **new, "user_id": uid}
                elif "merge-duplicates" in prefer:
                    old.update(new)
                else:
                    return self.out(200, [])
                return self.out(200, [view(old)]) if "return=representation" in prefer else self.out(201)

        def do_GET(self):
            if self.path.startswith(("/auth/", "/rest/")):
                return self.api("GET")
            if self.path.split("?")[0].split("#")[0] in ("/", "/index.html"):
                t = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
                assert "/*__SUPA__*/null" in t
                b = t.replace("/*__SUPA__*/null", json.dumps(conf(self)), 1).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                return self.wfile.write(b)
            return super().do_GET()

        do_POST = lambda self: self.api("POST")
        do_PATCH = lambda self: self.api("PATCH")
        do_PUT = lambda self: self.api("PUT")
    return H


@contextlib.contextmanager
def supa(captcha=None):
    S = Supa()
    base = [""]
    S.captcha = "OK" if captcha else None
    conf = lambda h: {"url": base[0], "key": "cle-de-test", **({"captcha": captcha} if captcha else {})}
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _handler(S, conf))
    srv.daemon_threads = True
    base[0] = S.base = f"http://127.0.0.1:{srv.server_address[1]}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield S
    finally:
        srv.shutdown()
        srv.server_close()
