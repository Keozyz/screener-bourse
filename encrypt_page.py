"""Chiffre screener.html en une page protégée par mot de passe.

Usage : PAGE_PASSWORD=... python encrypt_page.py screener.html site/index.html

La page produite ne contient que des données chiffrées (AES-256-GCM, clé dérivée du mot
de passe par PBKDF2-SHA256, 600 000 itérations). Elle se déchiffre dans le navigateur
(WebCrypto) une fois le bon mot de passe saisi. Sans le mot de passe, rien n'est lisible.
"""
import base64
import hashlib
import gzip
import os
import sys

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITER = 600_000

PAGE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>Equity Screener — accès protégé</title>
<style>
:root{color-scheme:light dark;--bg:#f4f5f7;--card:#fff;--text:#14171c;--muted:#5b636e;--border:#dfe3e8;--accent:#1f6fd1;--err:#c0392b}
@media (prefers-color-scheme:dark){:root{--bg:#0e1013;--card:#16181c;--text:#eceff3;--muted:#a3abb6;--border:#2a2e35;--accent:#4a9af0;--err:#ff7b7b}}
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--text);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
form{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:28px;width:min(380px,92vw);display:flex;flex-direction:column;gap:14px}
h1{margin:0;font-size:18px;display:flex;align-items:center;gap:10px}h1 i{width:10px;height:10px;border-radius:2px;background:#257de0;box-shadow:12px 0 0 #00b894,24px 0 0 #f2a600;margin-right:26px}
p{margin:0;color:var(--muted);font-size:13.5px}
input[type=password]{font:inherit;padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:transparent;color:inherit}
label{font-size:13px;color:var(--muted);display:flex;gap:8px;align-items:center}
button{font:inherit;font-weight:600;padding:10px;border:0;border-radius:8px;background:var(--accent);color:#fff;cursor:pointer}
button:disabled{opacity:.6;cursor:wait}#e{color:var(--err);font-size:13px;min-height:1em}
</style></head><body>
<form id="f" autocomplete="on">
  <h1><i></i>Equity Screener</h1>
  <p>Accès réservé. Saisissez le mot de passe qui vous a été communiqué.</p>
  <input type="password" id="p" placeholder="Mot de passe" autocomplete="current-password" required autofocus>
  <label><input type="checkbox" id="r"> Se souvenir sur cet appareil</label>
  <button id="b">Ouvrir</button><div id="e"></div>
  <p style="font-size:12px">Cours mis à jour chaque soir de semaine, actualités toutes les 30 minutes (dernière mise à jour : __DATE__).</p>
</form>
<script>
const SALT="__SALT__",IV="__IV__",IT=__ITER__,CT="__CT__",KEY="screener_key";
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function open_(raw){
  const key=await crypto.subtle.importKey("raw",raw,"AES-GCM",false,["decrypt"]);
  const gz=await crypto.subtle.decrypt({name:"AES-GCM",iv:b64(IV)},key,b64(CT));
  const html=await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  document.open();document.write(html);document.close();
}
async function derive(pw){
  const base=await crypto.subtle.importKey("raw",new TextEncoder().encode(pw),"PBKDF2",false,["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:b64(SALT),iterations:IT},base,256));
}
const saved=localStorage.getItem(KEY);
if(saved){open_(b64(saved)).catch(()=>localStorage.removeItem(KEY));}
document.getElementById("f").onsubmit=async e=>{
  e.preventDefault();const b=document.getElementById("b"),er=document.getElementById("e");
  b.disabled=true;b.textContent="Déchiffrement…";er.textContent="";
  const remember=document.getElementById("r").checked;
  try{const raw=await derive(document.getElementById("p").value);
    if(remember)localStorage.setItem(KEY,btoa(String.fromCharCode(...raw)));
    await open_(raw);
  }catch(x){er.textContent="Mot de passe incorrect.";b.disabled=false;b.textContent="Ouvrir";}
};
</script></body></html>"""


def main():
    src, dst = sys.argv[1], sys.argv[2]
    pw = os.environ.get("PAGE_PASSWORD")
    if not pw:
        sys.exit("PAGE_PASSWORD manquant")
    data = gzip.compress(open(src, "rb").read(), 9)
    # Sel fixe (propre à ce site) : la clé mémorisée par « Se souvenir sur cet appareil »
    # reste valable d'une mise à jour à l'autre. Le vecteur d'initialisation reste aléatoire.
    salt = hashlib.sha256(("screener-bourse/" + os.environ.get("PAGE_SALT", "v1")).encode()).digest()[:16]
    iv = os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())
    ct = AESGCM(key).encrypt(iv, data, None)
    e = lambda b: base64.b64encode(b).decode()
    date = os.environ.get("PAGE_DATE", "")
    out = (PAGE.replace("__SALT__", e(salt)).replace("__IV__", e(iv)).replace("__ITER__", str(ITER))
           .replace("__DATE__", date or "chaque samedi").replace("__CT__", e(ct)))
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    open(dst, "w").write(out)
    print(f"Page chiffrée : {dst} ({len(out) / 1e6:.1f} Mo)")


if __name__ == "__main__":
    main()
