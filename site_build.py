# -*- coding: utf-8 -*-
"""Mode « site » : page légère + données découpées, chargées à la demande.

    web/index.html              interface (template.html) + petit script de chargement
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
DETAIL_KEYS = ("chart", "news", "summary", "seg", "tech_checks", "series", "piotroski_detail", "qseries", "val_hist", "hist", "ops", "logo")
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


def file_id(cid):
    """Nom de fichier sûr pour un symbole (même règle côté navigateur : fileId())."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", cid)


def split_payload(payload):
    """-> (données principales, {id: détail de la fiche})."""
    main, details = dict(payload), {}
    comps = []
    for c in payload.get("companies", []):
        details[c["id"]] = {k: c[k] for k in DETAIL_KEYS if k in c}
        comps.append({k: v for k, v in c.items() if k not in DETAIL_KEYS})
    main["companies"] = comps
    main["split"] = True
    return main, details


def app_shell(template):
    """Interface du mode site : le script principal attend DATA (chargé par BOOT)."""
    assert template.count(APP_OPEN) == 1, "script principal introuvable dans template.html"
    html = template.replace("/*__DATA__*/null", "window.__DATA__")
    html = html.replace(APP_OPEN, '<script type="text/x-screener-app" id="app">\nconst DATA = ', 1)
    i = html.rindex("</body>")
    return html[:i] + BOOT + html[i:]


def dumps(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def write_site(payload, template, out_dir):
    """Écrit le site dans out_dir (remplacé). Renvoie {fichier: taille} pour le journal."""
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
    put("data/main.json", dumps(main))
    names = set()
    for cid, d in details.items():
        n = file_id(cid)
        assert n not in names, f"nom de fichier en double : {n}"
        names.add(n)
        put(f"data/charts/{n}.json", dumps(d))
    shutil.rmtree(out_dir, ignore_errors=True)
    os.replace(tmp, out_dir)
    return sizes
