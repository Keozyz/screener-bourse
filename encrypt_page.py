"""Chiffre le screener en une page protégée par mot de passe.

Usage : PAGE_PASSWORD=... python encrypt_page.py screener.html site/index.html   (fichier unique)
        PAGE_PASSWORD=... python encrypt_page.py --site web site                (mode site)

Mode site : chaque fichier de web/ (interface, data/main.json, data/charts/*.json) est compressé
puis chiffré dans site/<fichier>.bin ; site/index.html demande le mot de passe, déchiffre
l'interface, qui déchiffre ensuite ses données avec la même clé (gardée pour la session).

La page produite ne contient que des données chiffrées (AES-256-GCM, clé dérivée du mot
de passe par PBKDF2-SHA256, 600 000 itérations). Elle se déchiffre dans le navigateur
(WebCrypto) une fois le bon mot de passe saisi. Sans le mot de passe, rien n'est lisible.
"""
import base64
import hashlib
import json
import re
import gzip
import os
import shutil
import sys

import site_build as SB
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITER = 600_000

PAGE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><script>/*FRAME>*/(function(){var f;try{f=window.top!==window.self;}catch(e){f=true;}if(f){window.__FRAMED=true;document.documentElement.className="framed";}})();/*<FRAME*/</script><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">__PWA__<meta name="referrer" content="no-referrer"><title>ScreenX — accès protégé</title><link rel="icon" href="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2032%2032%22%20width%3D%2230%22%20height%3D%2230%22%3E%3Crect%20width%3D%2232%22%20height%3D%2232%22%20rx%3D%228%22%20fill%3D%22%23284a7e%22/%3E%3Cpath%20d%3D%22M9%209l14%2014%22%20stroke%3D%22%23ffffff%22%20stroke-opacity%3D%22.45%22%20stroke-width%3D%223.4%22%20stroke-linecap%3D%22round%22/%3E%3Cpath%20d%3D%22M8.5%2023.5L23%209%22%20stroke%3D%22%23ffffff%22%20stroke-width%3D%223.4%22%20stroke-linecap%3D%22round%22/%3E%3Cpath%20d%3D%22M17.5%208.5H23.5V14.5%22%20fill%3D%22none%22%20stroke%3D%22%23ffffff%22%20stroke-width%3D%223%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22/%3E%3C/svg%3E">
<style>
:root{color-scheme:light dark;--bg:#f4f5f7;--card:#fff;--text:#14171c;--muted:#5b636e;--border:#dfe3e8;--accent:#2f5590;--err:#b5473f}
@media (prefers-color-scheme:dark){:root{--bg:#0e1013;--card:#16181c;--text:#eceff3;--muted:#a3abb6;--border:#2a2e35;--accent:#4a6fa5;--err:#e08a80}}
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--text);font:15px/1.5 "IBM Plex Sans",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
form{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:28px;width:min(380px,92vw);display:flex;flex-direction:column;gap:14px}
h1{margin:0;font-size:18px;display:flex;align-items:center;gap:10px}h1 svg{flex:none}
p{margin:0;color:var(--muted);font-size:13.5px}
input[type=password]{font:inherit;padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:transparent;color:inherit}
label{font-size:13px;color:var(--muted);display:flex;gap:8px;align-items:center}
button{font:inherit;font-weight:600;padding:10px;border:0;border-radius:8px;background:var(--accent);color:#fff;cursor:pointer}
.framed body>*{display:none!important}.framed body>#framed{display:block!important}
button:disabled{opacity:.6;cursor:wait}#e{color:var(--err);font-size:13px;min-height:1em}
</style></head><body>
<form id="f" autocomplete="on">
  <h1><svg class="xlogo" viewBox="0 0 32 32" width="30" height="30" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#284a7e"/><path d="M9 9l14 14" stroke="#ffffff" stroke-opacity=".45" stroke-width="3.4" stroke-linecap="round"/><path d="M8.5 23.5L23 9" stroke="#ffffff" stroke-width="3.4" stroke-linecap="round"/><path d="M17.5 8.5H23.5V14.5" fill="none" stroke="#ffffff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>ScreenX</h1>
  <p data-i="intro">Accès réservé. Saisissez le mot de passe qui vous a été communiqué.</p>
  <input type="password" id="p" placeholder="Mot de passe" aria-label="Mot de passe" autocomplete="current-password" required autofocus>
  <label><input type="checkbox" id="r"> <span data-i="remember">Se souvenir sur cet appareil (30 jours)</span></label>
  <button id="b">Ouvrir</button><div id="e" role="status"></div>
  <p style="font-size:12px" data-i="upd">Cours mis à jour chaque soir de semaine, actualités toutes les 30 minutes (dernière mise à jour : __DATE__).</p>
</form>
<script>
/*PL>*/ // langue de la page (lot 1.2) : même choix que le site (localStorage « lang », sinon langue du navigateur)
var PL=(function(){if(!__I18N__)return "fr";var s=null;try{s=localStorage.getItem("lang");}catch(e){}if(s==="fr"||s==="en")return s;
  return /^fr\b/i.test(navigator.language||"fr")?"fr":"en";})();
var T=PL==="en"?{title:"ScreenX — protected access",intro:"Restricted access. Enter the password you were given.",pw:"Password",
  remember:"Remember on this device (30 days)",open:"Open",upd:"Prices updated every weekday evening, news every 30 minutes (last update: __DATE__).",
  dec:"Decrypting…",net:"The site cannot be reached right now. Check your connection, then try again.",bad:"Incorrect password.",wait:"Incorrect password. Try again in {n} s.",framed:"For security, ScreenX is not displayed inside another site. ",
  newtab:"Open ScreenX in a new tab"}
 :{title:"ScreenX — accès protégé",intro:"Accès réservé. Saisissez le mot de passe qui vous a été communiqué.",pw:"Mot de passe",
  remember:"Se souvenir sur cet appareil (30 jours)",open:"Ouvrir",upd:"Cours mis à jour chaque soir de semaine, actualités toutes les 30 minutes (dernière mise à jour : __DATE__).",
  dec:"Déchiffrement…",net:"Le site est injoignable pour le moment. Vérifiez votre connexion, puis réessayez.",bad:"Mot de passe incorrect.",wait:"Mot de passe incorrect. Nouvel essai possible dans {n} s.",framed:"Par sécurité, ScreenX ne s'affiche pas à l'intérieur d'un autre site. ",
  newtab:"Ouvrir ScreenX dans un nouvel onglet"};
document.documentElement.lang=PL;document.title=T.title;
[].forEach.call(document.querySelectorAll("[data-i]"),function(el){el.textContent=T[el.getAttribute("data-i")];});
(function(p,b){p.placeholder=T.pw;p.setAttribute("aria-label",T.pw);b.textContent=T.open;})(document.getElementById("p"),document.getElementById("b"));
/*<PL*/
</script>
<script>
if(window.__FRAMED){ // S3 : page intégrée dans un cadre (clickjacking) : ni formulaire, ni déchiffrement
  const d=document.createElement("p");d.id="framed";d.style.cssText="padding:24px;font:15px/1.5 sans-serif";
  const a=document.createElement("a");a.href=location.href;a.target="_blank";a.rel="noopener noreferrer";a.textContent=T.newtab;
  d.append(T.framed,a);document.body.append(d);
}else{
const SALT="__SALT__",IV="__IV__",IT=__ITER__,CT="__CT__",KEY="screener_key___SALTV__",TTL=30*864e5; // S2 : clé mémorisée 30 jours, nom lié à la version du sel
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function open_(raw,done){
  const key=await crypto.subtle.importKey("raw",raw,"AES-GCM",false,["decrypt"]);
  const gz=await crypto.subtle.decrypt({name:"AES-GCM",iv:b64(IV)},key,b64(CT));
  const html=await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  if(done)done();document.open();document.write(html);document.close();
}
async function derive(pw){
  const base=await crypto.subtle.importKey("raw",new TextEncoder().encode(pw),"PBKDF2",false,["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:b64(SALT),iterations:IT},base,256));
}
const LS={get(k){try{return localStorage.getItem(k);}catch(e){return null;}},set(k,v){try{localStorage.setItem(k,v);}catch(e){}},
  rm(k){try{localStorage.removeItem(k);}catch(e){}}}; // stockage bloqué : la page reste utilisable (mot de passe à chaque visite)
LS.rm("screener_key"); // ancien format (clé brute, sans date de fin) : supprimé
for(let i=0;;i++){let k;try{k=localStorage.key(i);}catch(e){break;}if(k==null)break;if(/^screener_key_/.test(k)&&k!==KEY){LS.rm(k);i--;}} // autre version du sel : clé périmée
const saved=(()=>{const v=LS.get(KEY);if(!v)return null;
  try{const o=JSON.parse(v);if(o&&typeof o.k==="string"&&typeof o.exp==="number"&&o.exp>Date.now()&&o.exp<=Date.now()+TTL)return o.k;}catch(e){}
  LS.rm(KEY);return null;})(); // expirée ou illisible : supprimée
__SITE_OPEN__
if(saved){open_(b64(saved)).catch(x=>{if(x.net)document.getElementById("e").textContent=T.net;else LS.rm(KEY);});}
document.getElementById("f").onsubmit=async e=>{
  e.preventDefault();const b=document.getElementById("b"),er=document.getElementById("e");
  b.disabled=true;b.textContent=T.dec;er.textContent="";
  const remember=document.getElementById("r").checked;
  try{const raw=await derive(document.getElementById("p").value);
    await open_(raw,()=>{LS.rm("screener_fail"); // mémorisé seulement si le mot de passe est bon
      if(remember)LS.set(KEY,JSON.stringify({k:btoa(String.fromCharCode(...raw)),exp:Date.now()+TTL}));});
  }catch(x){
    if(x.net){b.disabled=false;b.textContent=T.open;er.textContent=T.net;return;} // attente croissante après chaque essai raté (1 s, 2 s, 4 s… jusqu'à 30 s)
    const n=(+LS.get("screener_fail")||0)+1;LS.set("screener_fail",n);
    const w=Math.min(30,2**Math.min(n-1,5));er.textContent=T.wait.replace("{n}",w);
    setTimeout(()=>{b.disabled=false;b.textContent=T.open;er.textContent=T.bad;},w*1000);}
};
}
</script></body></html>"""


# Mode site : l'interface est dans app.bin ; la clé est gardée pour la session (sessionStorage) afin
# que l'interface déchiffre data/main.json.bin et les fiches data/charts/*.json.bin.
SITE_OPEN = r"""async function open_(raw,done){
  const key=await crypto.subtle.importKey("raw",raw,"AES-GCM",false,["decrypt"]);
  let b;try{const r=await fetch("app.bin?v="+Date.now()); if(!r.ok) throw new Error("app.bin "+r.status);
    b=new Uint8Array(await r.arrayBuffer());}catch(x){x.net=true;throw x;} // panne ou publication en cours : ce n'est pas le mot de passe
  const gz=await crypto.subtle.decrypt({name:"AES-GCM",iv:b.slice(0,12)},key,b.slice(12));
  window.__screener_k=btoa(String.fromCharCode(...raw)); // gardée aussi en mémoire si le stockage est bloqué
  try{sessionStorage.setItem("screener_k",window.__screener_k);}catch(e){}
  const html=await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  if(done)done();document.open();document.write(html);document.close();
}"""
ENC_MARK = "/*__ENC__*/false"


def salt_version(env=None):
    """Version du sel (PAGE_SALT, « v1 » par défaut), réduite à des caractères sûrs : elle entre dans le nom de la clé
    mémorisée par « Se souvenir sur cet appareil ». Changer PAGE_SALT invalide donc toutes les clés mémorisées."""
    v = (os.environ if env is None else env).get("PAGE_SALT", "v1")
    if re.fullmatch(r"[A-Za-z0-9_-]{1,32}", v):
        return v
    return "h" + hashlib.sha256(v.encode()).hexdigest()[:12]


def site_salt():
    # Sel fixe (propre à ce site) : la clé mémorisée par « Se souvenir sur cet appareil »
    # reste valable d'une mise à jour à l'autre. Le vecteur d'initialisation reste aléatoire.
    return hashlib.sha256(("screener-bourse/" + os.environ.get("PAGE_SALT", "v1")).encode()).digest()[:16]


def derive(pw, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())


def encrypt_blob(key, data):
    """gzip puis AES-256-GCM -> iv (12 octets) + texte chiffré (format lu par le navigateur)."""
    iv = os.urandom(12)
    return iv + AESGCM(key).encrypt(iv, gzip.compress(data, 9), None)


def decrypt_blob(key, blob):
    return gzip.decompress(AESGCM(key).decrypt(blob[:12], blob[12:], None))


def i18n_flag(html):
    """Version anglaise activée dans l'interface (FEATURES.i18n de template.html) : la page de mot de passe suit."""
    if isinstance(html, bytes):
        html = html.decode("utf-8", "replace")
    m = re.search(r"const FEATURES=\{i18n:(true|false)\}", html or "")
    return bool(m and m.group(1) == "true")


def password_page(salt, iv=b"", ct=b"", site=False, i18n=False):
    e = lambda b: base64.b64encode(b).decode()
    date = os.environ.get("PAGE_DATE", "")
    page = PAGE
    if site:  # remplace la fonction open_ (contenu chiffré inline) par la version qui lit app.bin
        a = page.index("async function open_(raw,done){")
        b = page.index("}\n", page.index("document.close();", a)) + 2
        page = page[:a] + page[b:]
    page = page.replace("__SITE_OPEN__", SITE_OPEN if site else "").replace("__PWA__", SB.PWA_HEAD if site else "")
    return (page.replace("__SALT__", e(salt)).replace("__IV__", e(iv)).replace("__ITER__", str(ITER))
            .replace("__I18N__", "true" if i18n else "false").replace("__DATE__", date or "—").replace("__SALTV__", salt_version()).replace("__CT__", e(ct)))


SUPA_MARK = b"/*__SUPA__*/null"


def supa_config(env=None):
    """Configuration publique des comptes (Supabase) lue dans les secrets SUPABASE_URL et SUPABASE_ANON_KEY.

    Renvoie le JSON à placer dans la page, ou b"null" (comptes inactifs) si un secret manque ou paraît invalide.
    La clé « anon » / « publishable » est publique par conception : la sécurité repose sur les règles RLS de la base.
    """
    env = os.environ if env is None else env
    url = (env.get("SUPABASE_URL") or "").strip().rstrip("/")
    url = re.sub(r"/(rest|auth)/v1$", "", url)  # adresse copiée depuis la page API : https://xxxx.supabase.co/rest/v1/
    key = (env.get("SUPABASE_ANON_KEY") or "").strip()
    if not url and not key:
        return b"null"
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url):
        print("::warning::SUPABASE_URL invalide (attendu : https://xxxx.supabase.co) : comptes désactivés")
        return b"null"
    if not re.fullmatch(r"[A-Za-z0-9._-]{30,}", key) or key.startswith("sb_secret_"):
        print("::warning::SUPABASE_ANON_KEY invalide (clé « anon » ou « publishable » attendue, jamais la clé secrète) : comptes désactivés")
        return b"null"
    out = {"url": url, "key": key}
    # Vérification anti-robot (facultative) : clé de site Cloudflare Turnstile, publique par conception.
    # La clé secrète correspondante se colle dans Supabase (Authentication → Attack Protection), jamais ici.
    cap = (env.get("SUPABASE_CAPTCHA_SITEKEY") or "").strip()
    if cap:
        if re.fullmatch(r"[0-3]x[0-9A-Za-z_-]{10,60}", cap):
            out["captcha"] = cap
        else:
            print("::warning::SUPABASE_CAPTCHA_SITEKEY invalide (clé de site Turnstile attendue, commençant par 0x) : vérification anti-robot désactivée")
    # Notifications (lot 7, facultatif) : clé publique VAPID, 65 octets commençant par 4. La clé privée (32 octets) est refusée ici.
    vap = (env.get("VAPID_PUBLIC_KEY") or "").strip()
    if vap:
        if re.fullmatch(r"B[A-Za-z0-9_-]{86}", vap):
            out["push"] = vap
        else:
            print("::warning::VAPID_PUBLIC_KEY invalide (clé PUBLIQUE attendue, 87 caractères commençant par B) : notifications désactivées")
    return json.dumps(out).encode()


MIN_PW = 14


def password_warning(pw):
    """Message (sans jamais afficher le mot de passe ni sa longueur) si le mot de passe de la page est trop court :
    la page chiffrée et son sel sont publics, donc attaquables hors ligne sans limite d'essais."""
    if len(pw) < MIN_PW:
        return (f"Le mot de passe de la page fait moins de {MIN_PW} caractères : une page chiffrée peut être attaquée "
                "hors ligne sans limite d'essais. Choisissez une phrase de 4 mots ou plus (secret PAGE_PASSWORD).")
    return None


def check_password(pw, env=None):
    """S1 : arrête le build si le mot de passe est trop court. ALLOW_WEAK_PASSWORD=1 : tests locaux seulement."""
    env = os.environ if env is None else env
    msg = password_warning(pw)
    if not msg:
        return
    if env.get("ALLOW_WEAK_PASSWORD") == "1" and not env.get("GITHUB_ACTIONS"):
        print("::warning::" + msg + " (accepté : ALLOW_WEAK_PASSWORD=1, test local)")
        return
    sys.exit("::error::" + msg)


def encrypt_site(src_dir, dst_dir, pw):
    salt = site_salt()
    key = derive(pw, salt)
    shutil.rmtree(dst_dir, ignore_errors=True)
    n, total = 0, 0
    for root, _, files in os.walk(src_dir):
        for name in files:
            src = os.path.join(root, name)
            rel = os.path.relpath(src, src_dir)
            if rel.replace(os.sep, "/").startswith(SB.PLAIN):
                continue  # manifeste, icônes et police : publiés en clair ci-dessous
            data = open(src, "rb").read()
            if rel == "index.html":
                rel, data = "app.bin", data.replace(ENC_MARK.encode(), b"true").replace(SUPA_MARK, supa_config(), 1)
                # connexions limitées au projet Supabase du site (ou à aucun), et non à tous ceux de supabase.co
                url = (json.loads(supa_config()) or {}).get("url", "")
                data = data.replace(b" https://*.supabase.co", (" " + url).encode() if url else b"", 1)
                assert b"const ENC=true" in data, "marqueur de chiffrement absent de index.html"
            else:
                rel += ".bin"
            dst = os.path.join(dst_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            blob = encrypt_blob(key, data)
            open(dst, "wb").write(blob)
            n, total = n + 1, total + len(blob)
    SB.write_pwa(dst_dir)  # appli installable : nom et logo seulement
    page = password_page(salt, site=True, i18n=i18n_flag(open(os.path.join(src_dir, "index.html"), "rb").read()))
    open(os.path.join(dst_dir, "index.html"), "w").write(page)
    print(f"Site chiffré : {dst_dir} ({n} fichiers, {total / 1e6:.1f} Mo)")


def main():
    pw = os.environ.get("PAGE_PASSWORD")
    if not pw:
        sys.exit("PAGE_PASSWORD manquant")
    check_password(pw)
    if sys.argv[1] == "--site":
        return encrypt_site(sys.argv[2], sys.argv[3], pw)
    src, dst = sys.argv[1], sys.argv[2]
    raw = open(src, "rb").read()
    data = gzip.compress(raw, 9)
    salt = site_salt()
    iv = os.urandom(12)
    ct = AESGCM(derive(pw, salt)).encrypt(iv, data, None)
    out = password_page(salt, iv, ct, i18n=i18n_flag(raw))
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    open(dst, "w").write(out)
    print(f"Page chiffrée : {dst} ({len(out) / 1e6:.1f} Mo)")


if __name__ == "__main__":
    main()
