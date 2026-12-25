# -*- coding: utf-8 -*-
"""Mode « site » : page légère + données découpées, chargées à la demande.

    web/index.html              interface (src/, assemblée par template()) + petit script de chargement
    web/data/main.json          liste, notes, thèmes, marchés, actualités (accueil, listes, cartes)
    web/data/charts/<id>.json   détail d'une fiche : graphique, actualités de la société, description,
                                ventilation du CA, séries financières… chargé à l'ouverture de la fiche

Le mode « fichier unique » (update_data.py --single-file) reste disponible : tout dans screener.html.
Sur GitHub, encrypt_page.py --site chiffre chacun de ces fichiers (voir ce script).
"""
import json
import os
import re
import shutil

# Champs utilisés uniquement dans la fiche société (gros volumes) -> fichiers par société
DETAIL_KEYS = ("chart", "news", "summary", "seg", "tech_checks", "series", "piotroski_detail", "qseries", "val_hist", "hist", "ops", "logo", "res", "dvh", "dvr", "shy", "ins", "f13", "mo", "vc", "tgt_d", "tr_ytd", "tr_1y")
ETF_DETAIL = ("chart", "mo", "sec", "top", "dvr", "hs", "logo")  # lot 6 : fiche ETF
# champs de la collecte que la page ne lit nulle part (aucun ne sert à la note) : gardés dans data/screener.json, pas envoyés
PAGE_DROP = ("ebitda", "fcf_cagr3", "chg_5d", "eps_q_growth", "div_5y_avg", "founded", "pea_reason", "sk_nq")
APP_OPEN = "<script>\nconst DATA = "
ENC_MARK = "/*__ENC__*/false"

BOOT = r"""<script>
/* Chargement du mode site : data/main.json puis lancement de l'interface ; détail des fiches à la demande.
   Version chiffrée (GitHub) : fichiers .bin (AES-GCM, clé dérivée du mot de passe, gardée pour la session). */
(function(){
  if(window.__FRAMED) return; // S3 : page intégrée dans un cadre : aucune donnée chargée
  const ENC=""" + ENC_MARK + r""";
  const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  let keyP=null;
  const key=()=>keyP||(keyP=(()=>{const rd=f=>{try{return f();}catch(e){return null;}};
    const raw=window.__screener_k||rd(()=>sessionStorage.getItem('screener_k')); // posée par la page de mot de passe (S2 : la clé mémorisée y est vérifiée et datée)
    if(!raw) return Promise.reject(new Error('clé de déchiffrement absente : rouvrez la page'));
    return crypto.subtle.importKey('raw',b64(raw),'AES-GCM',false,['decrypt']);})());
  window.__fetchJSON=async(path,v)=>{
    const url=path+(ENC?'.bin':'')+(v?'?v='+encodeURIComponent(v):'');
    const r=await fetch(url); if(!r.ok) throw new Error(path+' : HTTP '+r.status);
    if(!ENC) return r.json();
    const b=new Uint8Array(await r.arrayBuffer());
    const pt=await crypto.subtle.decrypt({name:'AES-GCM',iv:b.slice(0,12)},await key(),b.slice(12));
    return JSON.parse(await new Response(new Blob([pt]).stream().pipeThrough(new DecompressionStream('gzip'))).text());
  };
  window.__fetchJSON('data/main.json',Date.now()).then(d=>{
    window.__DATA__=d;
    const s=document.createElement('script'); s.textContent=document.getElementById('app').textContent;
    document.body.appendChild(s);
  }).catch(e=>{
    document.body.insertAdjacentHTML('afterbegin','<div style="position:fixed;inset:0;z-index:99;background:var(--bg,#fff);padding:24px;font:15px/1.5 sans-serif">'+
      'Impossible de charger les données ('+String(e.message).replace(/</g,'&lt;')+').<br>Ouvrez la page via un serveur web '+
      '(<code>python3 -m http.server</code> dans le dossier) ou générez le fichier unique avec <code>--single-file</code>.</div>');
  });
})();
</script>
"""


# Appli installable (écran d'accueil du téléphone) : manifeste et icônes servis en clair, sans aucune donnée
# (seulement le nom et le logo, déjà visibles sur la page de mot de passe). Le contenu reste chiffré.
ROOT = os.path.dirname(os.path.abspath(__file__))
PLAIN = ("manifest.webmanifest", "sw.js", "icons/", "fonts/")  # fichiers du site jamais chiffrés
FONTS = ("ibm-plex-sans-latin.woff2", "ibm-plex-sans-latin-ext.woff2", "OFL.txt")  # police IBM Plex Sans, licence OFL
ICONS = ("icon-192.png", "icon-512.png", "apple-touch-icon.png")
MANIFEST = {
    "name": "ScreenX — S&P 500 · STOXX 600", "short_name": "ScreenX", "lang": "fr", "dir": "ltr",
    "start_url": "./", "scope": "./", "display": "standalone", "orientation": "any",
    "background_color": "#0b0e13", "theme_color": "#10151c",
    "icons": [{"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
              {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
              {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
}
# Police hébergée avec le site : aucune requête vers un tiers. latin-ext n'est chargé que si une page contient ces lettres.
FONT_CSS = "".join(
    '@font-face{font-family:"IBM Plex Sans";font-style:normal;font-weight:400 700;font-display:swap;'
    f'src:url(fonts/{f}) format("woff2");unicode-range:{r}}}' for f, r in (
        (FONTS[0], "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,"
                   "U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"),
        (FONTS[1], "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,"
                   "U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113,U+2C60-2C7F,U+A720-A7FF")))
PWA_HEAD = (f'<style>{FONT_CSS}</style>'
            '<link rel="manifest" href="manifest.webmanifest">'
            '<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">'
            '<meta name="theme-color" content="#10151c">'
            '<meta name="mobile-web-app-capable" content="yes">'
            '<meta name="apple-mobile-web-app-capable" content="yes">'
            '<meta name="apple-mobile-web-app-title" content="ScreenX">'
            '<meta name="apple-mobile-web-app-status-bar-style" content="black">')


I18N_EN = os.path.join(ROOT, "i18n", "en.json")  # dictionnaire anglais : texte français -> traduction


def i18n_en():
    try:
        with open(I18N_EN, encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str)}
    except (OSError, ValueError):
        return {}


def write_pwa(out_dir):
    """Manifeste, icônes et police dans out_dir."""
    os.makedirs(os.path.join(out_dir, "fonts"), exist_ok=True)
    for n in FONTS:
        shutil.copyfile(os.path.join(ROOT, "fonts", n), os.path.join(out_dir, "fonts", n))
    os.makedirs(os.path.join(out_dir, "icons"), exist_ok=True)
    for n in ICONS:
        shutil.copyfile(os.path.join(ROOT, "icons", n), os.path.join(out_dir, "icons", n))
    shutil.copyfile(os.path.join(ROOT, "sw.js"), os.path.join(out_dir, "sw.js"))  # lot 7 : réception des notifications
    with open(os.path.join(out_dir, "manifest.webmanifest"), "w", encoding="utf-8") as f:
        json.dump(MANIFEST, f, ensure_ascii=False, indent=1)


def file_id(cid):
    """Nom de fichier sûr pour un symbole (même règle côté navigateur : fileId())."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", cid)


def template():
    """Page complète : src/page.html, où chaque ligne « /*@@ fichier */ » est remplacée par ce fichier de src/, tel quel et dans l'ordre."""
    def rd(name):
        with open(os.path.join(ROOT, "src", name), encoding="utf-8") as f:
            return f.read()
    return re.sub(r"(?m)^/\*@@ (\S+) \*/\n", lambda m: rd(m[1]), rd("page.html"))


def small_chart(v, levels=44):
    """Mini-graphique de 22 px de haut : 45 niveaux suffisent. Le sens (dernier point au-dessus ou au-dessous du premier) est conservé."""
    if not v or len(v) < 2:
        return None
    a, r = min(v), max(v) - min(v)
    q = [round((x - a) / r * levels) if r else 0 for x in v]
    if v[-1] < v[0] and q[-1] >= q[0]:
        q[0] = q[-1] + 1
    return q


def sparks(details):
    """Retire les mini-graphiques des détails -> {id: niveaux} (data/spark.json, lu après l'affichage de la liste)."""
    return details.pop("__spark__", None) or {}


def split_payload(payload):
    """-> (données principales, {id: détail de la fiche})."""
    main, details = dict(payload), {}
    comps = []
    for c in payload.get("companies", []):
        details[c["id"]] = {k: c[k] for k in DETAIL_KEYS if k in c}
        comps.append({k: v for k, v in c.items() if k not in DETAIL_KEYS and k not in PAGE_DROP and k != "spark"})
    main["companies"] = comps
    if payload.get("etfs"):  # lot 6 : une ligne par ETF dans la page ; graphique, répartition et positions à l'ouverture de la fiche
        main["etfs"] = [{k: v for k, v in e.items() if k not in ETF_DETAIL and k != "spark"} for e in payload["etfs"]]
        for e in payload["etfs"]:
            assert e["id"] not in details, f"ETF et société de même code : {e['id']}"
            details[e["id"]] = {k: e[k] for k in ETF_DETAIL if k in e}
    small = {c["id"]: small_chart(c["spark"]) for c in [*payload.get("companies", []), *(payload.get("etfs") or [])] if c.get("spark")}
    if small:
        details["__spark__"] = {k: v for k, v in small.items() if v}
    hold = main.pop("ehold", None)
    if hold:
        details["__ehold__"] = hold
    main["split"] = True
    # Lot 2.2 / 2.5 : séries longues chargées à la demande (graphiques 5 ans et Max, comparaison, performances en euros)
    ext = {}
    mk = {}
    for k, m in (payload.get("markets") or {}).items():
        m = dict(m)
        ch = m.get("chart")
        if isinstance(ch, dict) and "w" in ch:
            ext.setdefault("idx_w", {})[k] = ch["w"]
            m["chart"] = {kk: vv for kk, vv in ch.items() if kk not in ("w", "p")}
        mk[k] = m
    if mk:
        main["markets"] = mk
    if payload.get("fx_hist"):
        ext["fx"] = payload["fx_hist"]
    main.pop("fx_hist", None)
    if payload.get("fx_d"):
        ext["fx_d"] = payload["fx_d"]
    main.pop("fx_d", None)
    main.pop("base", None)  # valeurs de la collecte complète : servent à la mise à jour du soir, pas à la page
    if payload.get("fx_m"):
        ext["fx_m"] = payload["fx_m"]
    main.pop("fx_m", None)
    pages = main.pop("fpages", None)  # lot 5.2 : pages des fonds, lues seulement à leur ouverture
    if pages:
        details["__funds__"] = pages
    ft = main.pop("ftable", None)  # valeurs des filtres aux deux dernières séances, lues seulement si une alerte en dépend
    if ft:
        details["__ftable__"] = ft
    al = main.pop("alerts", None)  # lot 7 : faits des 14 derniers jours, lus par le centre d'alertes
    if al:
        details["__alerts__"] = al
    main["ext"] = sorted(ext)
    if ext:
        details["__ext__"] = ext
    return main, details


def app_shell(template):
    """Interface du mode site : le script principal attend DATA (chargé par BOOT)."""
    assert template.count(APP_OPEN) == 1, "script principal introuvable dans src/page.html"
    html = template.replace("/*__DATA__*/null", "window.__DATA__")
    html = html.replace("\n<title>", "\n" + PWA_HEAD + "\n<title>", 1)  # mode site seulement (le fichier unique n'a pas d'icônes à côté)
    html = html.replace(APP_OPEN, '<script type="text/x-screener-app" id="app">\nconst DATA = ', 1)
    i = html.rindex("</body>")
    return html[:i] + BOOT + html[i:]


def dumps(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def write_site(payload, template, out_dir, live=None):
    """Écrit le site dans out_dir (remplacé). Renvoie {fichier: taille} pour le journal.
    live : cours en séance pour les cartes (live.py) ; data/live.json est toujours écrit (vide hors séance)."""
    main, details = split_payload(payload)
    tmp = out_dir.rstrip("/") + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "data", "charts"))
    sizes = {}

    def put(rel, text):
        p = os.path.join(tmp, rel)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        sizes[rel] = os.path.getsize(p)

    put("index.html", app_shell(template))
    write_pwa(tmp)
    put("data/main.json", dumps(main))
    os.makedirs(os.path.join(tmp, "data", "i18n"), exist_ok=True)
    put("data/i18n/en.json", dumps(i18n_en()))  # chargé seulement par les visiteurs en anglais
    put("data/live.json", dumps(live if isinstance(live, dict) and isinstance(live.get("q"), dict) else {"at": None, "q": {}}))
    names = set()
    ext = details.pop("__ext__", None)
    if ext:
        put("data/ext.json", dumps(ext))
    pages = details.pop("__funds__", None)
    if pages:
        put("data/funds.json", dumps(pages))
    put("data/spark.json", dumps(sparks(details)))
    put("data/table.json", dumps(details.pop("__ftable__", None) or {}))
    put("data/alerts.json", dumps(details.pop("__alerts__", None) or {"f": []}))
    hold = details.pop("__ehold__", None)
    if hold:  # compositions complètes : chevauchement et transparence du portefeuille, un fichier par ETF
        os.makedirs(os.path.join(tmp, "data", "etf"))
        for k, h in hold.items():
            put(f"data/etf/{file_id(k)}.json", dumps(h))
    for cid, d in details.items():
        n = file_id(cid)
        assert n not in names, f"nom de fichier en double : {n}"
        names.add(n)
        put(f"data/charts/{n}.json", dumps(d))
    shutil.rmtree(out_dir, ignore_errors=True)
    os.replace(tmp, out_dir)
    return sizes
