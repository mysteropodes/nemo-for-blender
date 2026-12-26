"""L'habillage de Blender revient-il comme il était ? Un Blender à fenêtre par cas, chacun dans une copie du même profil : fermer et rouvrir, recharger, mettre à jour, désactiver, désinstaller, thème changé après coup, mise à jour depuis la 0.8.2.
  python tests/habillage.py --blender <programme> --zip <nemo_kit.zip> --out <dossier vide>
Sort avec 1 si un cas rate."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

P = argparse.ArgumentParser()
for a in ("blender", "zip", "out"):
    P.add_argument("--" + a, required=True)
A = P.parse_args()
OUT = os.path.abspath(A.out).replace("\\", "/")
os.makedirs(OUT + "/base", exist_ok=True)
TETE = '''import bpy, json, os, sys
K, O = "bl_ext.user_default.nemo_kit", os.environ["O"]; C = lambda: bpy.context.preferences
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
ANCIENS = ("system.use_region_overlap", "view.show_splash", "view.use_translate_interface", "view.use_translate_tooltips", "view.use_translate_reports")
def lire():
    out = {}
    def va(o, ou, n):                                      # tout le thème, et tout ce que l'habillage a pu toucher
        for p in o.bl_rna.properties:
            if p.identifier in ("rna_type", "name", "filepath"): continue
            v = getattr(o, p.identifier)
            if p.type == "POINTER":
                if v is not None and n < 7: va(v, ou + p.identifier + ".", n + 1)
            elif p.type in {"FLOAT", "INT", "BOOLEAN", "ENUM", "STRING"} and not p.is_readonly: out[ou + p.identifier] = [round(q, 3) for q in v] if getattr(p, "is_array", False) else round(v, 3) if isinstance(v, float) else v
    va(C().themes[0], "", 0)
    for q in ("view.font_path_ui", "view.border_width", *ANCIENS): a, b = q.split("."); out["@" + q] = getattr(getattr(C(), a), b)
    return out
def proche(a, b): return a == b or not isinstance(a, (str, bool)) and not isinstance(b, (str, bool)) and all(abs(x - y) < .005 for x, y in zip(*(q if isinstance(q, list) else [q] for q in (a, b))))
def meme(k, a, b): return os.path.basename(a) == os.path.basename(b) if k == "@view.font_path_ui" else proche(a, b)      # chaque cas a son dossier
def ecarts(a, b): return sorted(k for k in a if not meme(k, a[k], b.get(k)))
def garde(n): json.dump(lire(), open(f"{O}/{n}.json", "w"))
def relit(n): return json.load(open(f"{O}/{n}.json"))
def plus_tard(f, t=1.5):
    def g():
        import traceback
        try: f()
        except Exception: print("ECHEC"); traceback.print_exc()
    bpy.app.timers.register(g, first_interval=t, persistent=True)
def fin(): bpy.ops.wm.save_userpref(); print("FIN", flush=True); bpy.ops.wm.quit_blender()
'''
MET = '''
def f():
    garde("avant"); v = C().view; bpy.ops.nemo_kit.theme(); garde("kit"); q = ecarts(relit("avant"), relit("kit"))
    ok("l'habillage change le thème, la police et les bordures", len(q) > 100 and "@view.font_path_ui" in q, len(q)); ok("et aucun autre réglage", not [k for k in q if k[0] == "@" and k not in ("@view.font_path_ui", "@view.border_width")], [k for k in q if k[0] == "@"]); fin()
plus_tard(f)
'''
# un profil laissé par la 0.8.2 ou la 0.8.3 : son habillage réglait aussi le chevauchement des volets, l'écran d'accueil et la traduction
VIEUX = '''
def f():
    from bl_ext.user_default.nemo_kit import theme
    s, v = C().system, C().view; s.use_region_overlap = True; v.show_splash = True; v.use_translate_interface = v.use_translate_tooltips = v.use_translate_reports = False; garde("avant")
    b = {"@" + k: getattr(getattr(C(), k.split(".")[0]), k.split(".")[1]) for k in ANCIENS}; theme.apply(); p = theme.prefs(); p.theme_backup = json.dumps({**json.loads(p.theme_backup), **b})
    for k, x in theme.AVANT.items(): setattr(getattr(C(), k.split(".")[0]), k.split(".")[1], x)
    garde("kit"); fin()
plus_tard(f)
'''
GESTES = {"fermer": "", "recharger": "bpy.ops.script.reload()", "maj": 'bpy.ops.extensions.package_install_files("EXEC_DEFAULT", filepath=os.environ["ZIP"], repo="user_default", enable_on_install=True, overwrite=True)',
          "desactiver": "bpy.ops.preferences.addon_disable(module=K)", "desinstaller": 'bpy.ops.extensions.package_uninstall("EXEC_DEFAULT", repo_index=next(i for i, r in enumerate(C().extensions.repos) if r.module == "user_default"), pkg_id="nemo_kit")',
          "bouton": "bpy.ops.nemo_kit.theme(restore=True)"}
FAIT = '''
def f():
    if os.environ["CAS"] == "change":
        t = C().themes[0]; t.view_3d.object_active = (1, 0, .5); t.user_interface.wcol_tool.inner = (.1, .6, .2, 1); C().view.border_width = 7; garde("kit")
    if os.environ["GESTE"]: exec(os.environ["GESTE"])
    plus_tard(fin)
plus_tard(f)
'''
MIENS = ("view_3d.object_active", "user_interface.wcol_tool.inner", "@view.border_width")
VOIT = '''
def f():
    ici, k, a, cas = lire(), relit("kit"), relit("avant"), os.environ["CAS"]
    if os.environ["RESTE"]: ok(cas + " : l'habillage reste", not ecarts(k, ici) and K in C().addons, ecarts(k, ici)[:6])
    else:
        miens = ''' + repr(MIENS) + ''' if cas == "change" else (); q = [x for x in ecarts(a, ici) if x not in miens]
        ok(cas + " : tout est comme avant", not q, [(x, a[x], ici.get(x)) for x in q[:6]])
        if miens: ok("change : ce qui a été changé à la main reste", all(proche(k[x], ici[x]) for x in miens), [(x, ici[x]) for x in miens])
    print("FIN", flush=True); bpy.ops.wm.quit_blender()
plus_tard(f)
'''


def blender(nom, profil, texte, **env):
    p = f"{OUT}/{nom}.py"
    with open(p, "w", encoding="utf-8") as f:
        f.write(TETE + texte)
    q = subprocess.run([A.blender, "--offline-mode", "--window-geometry", "0", "0", "1400", "900", *([] if sys.platform == "darwin" else ["--gpu-backend", "opengl"]), "--python", p], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300,
                       env={**os.environ, "BLENDER_USER_RESOURCES": profil, "O": OUT, "ZIP": os.path.abspath(A.zip), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", **env})
    s = q.stdout.decode("utf-8", "replace").replace("\r", "")
    rate = bool(re.search("ECHEC|Traceback", s)) or "\nFIN" not in s
    print(f"== {nom} : {q.returncode}", *[l for l in s.splitlines() if l.startswith("RESULTAT")], sep="\n   ", flush=True)
    if rate:
        print(s[-3000:], flush=True)
    return not rate


q = subprocess.run([A.blender, "--offline-mode", "--command", "extension", "install-file", "-r", "user_default", "-e", os.path.abspath(A.zip)], env={**os.environ, "BLENDER_USER_RESOURCES": OUT + "/base"}, stdin=subprocess.DEVNULL)
bons = [q.returncode == 0]
for depart, texte, L in (("neuf", MET, ("fermer", "recharger", "maj", "desactiver", "desinstaller", "bouton", "change")), ("vieux", VIEUX, ("fermer", "desactiver", "bouton"))):
    shutil.copytree(OUT + "/base", f"{OUT}/{depart}")
    bons.append(blender("pose_" + depart, f"{OUT}/{depart}", texte))
    kit = open(OUT + "/kit.json").read()
    for cas in L:
        profil = f"{OUT}/{depart}_{cas}"
        shutil.copytree(f"{OUT}/{depart}", profil)
        with open(OUT + "/kit.json", "w") as f:
            f.write(kit)
        env = {"CAS": cas, "GESTE": GESTES.get(cas, GESTES["desactiver"]), "RESTE": "1" if cas in ("fermer", "recharger", "maj") else ""}
        bons += [blender(f"{depart}_{cas}", profil, FAIT, **env), blender(f"{depart}_{cas}_rouvert", profil, VOIT, **env)]
# les textes du kit suivent la langue de Blender, même quand sa traduction à lui est éteinte
for lang in ("fr_FR", "en_US"):
    p = f"{OUT}/langue_{lang}"
    shutil.copytree(OUT + "/base", p)
    bons.append(blender("langue_" + lang, p, f'v = C().view; v.language = "{lang}"; v.use_translate_interface = v.use_translate_tooltips = v.use_translate_reports = False; plus_tard(fin)'))
    bons.append(blender(f"langue_{lang}_rouvert", p, f"""
from bl_ext.user_default.nemo_kit import depart, langue
ok("{lang}, traduction de Blender éteinte", not C().view.use_translate_interface and langue.EN == {lang == 'en_US'} and depart.AK_OT_start.bl_label == {"Create the Motion workspace" if lang == "en_US" else "Créer l'espace Motion"!r}, (langue.EN, depart.AK_OT_start.bl_label))
plus_tard(fin)"""))
print("habillage :", "bon" if all(bons) else "RATE")
sys.exit(not all(bons))
