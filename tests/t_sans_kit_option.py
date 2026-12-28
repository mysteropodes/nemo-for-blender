"""La case « Modes de fusion exacts sans Nemo Kit » : cochée, le projet emporte le lecteur et Blender avertit ; décochée, aucun script dans le fichier, aucun avertissement,
des modes approchés dans la vue. Le rendu est le même dans les deux cas, et repasser d'un choix à l'autre ne laisse rien"""
import os, sys, subprocess, json; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fusion, sans_kit, lecteur
import sans_kit_cas as K
D = OUT + "/option"; os.makedirs(D + "/vide", exist_ok=True); P = bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences; avant = P.reader
def image(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(v); bpy.data.images.remove(i); return v.reshape(-1, 4)[:, :3]
def rend(p): s = bpy.context.scene; s.frame_set(24); s.render.image_settings.media_type = "IMAGE"; s.render.image_settings.file_format = "PNG"; s.render.filepath = p; bpy.ops.render.render(write_still=True); return image(p)
open(D + "/nu.py", "w").write("""import bpy, sys, json
d, n = sys.argv[-2:]; R = {}
for permis in (False, True):
    bpy.ops.wm.open_mainfile(filepath=f"{d}/{n}.blend", use_scripts=permis); s = bpy.context.scene
    R[str(permis)] = {"avertit": bpy.app.autoexec_fail, "textes": [t.name for t in bpy.data.texts], "scripts": [q.driver.expression for h in (*bpy.data.scenes, *bpy.data.objects, *bpy.data.materials) if h.animation_data for q in h.animation_data.drivers if q.driver.type == "SCRIPTED" and not q.driver.is_simple_expression],
        "approche": any("ak_sans" in q for q in bpy.data.scenes), "matieres": sum(any(x.name.startswith("AK sans kit") for x in m.node_tree.nodes) for m in bpy.data.materials if m.node_tree)}
s.frame_set(24); s.render.filepath = f"{d}/{n}_nu.png"; bpy.ops.render.render(write_still=True); json.dump(R, open(f"{d}/{n}.json", "w"))
""")
env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"
def nu(n):
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py", "--", D, n], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600); p = f"{D}/{n}.json"
    return json.load(open(p)) if os.path.exists(p) else print("ECHEC Blender nu", (x.stdout + x.stderr)[-800:])
def orphelins():
    """Les noms que le lecteur demande et que son texte ne contient pas : dans la vue, il s'arrêterait dessus"""
    import builtins, types; ns = {"__name__": "lecteur_seul"}; exec(compile(sans_kit.source(), "lecteur", "exec"), ns); out = set()
    def lit(c):
        import dis; out.update(i.argval for i in dis.get_instructions(c) if i.opname in ("LOAD_GLOBAL", "LOAD_NAME") and i.argval not in ns and not hasattr(builtins, i.argval)); [lit(q) for q in c.co_consts if isinstance(q, types.CodeType)]
    for f in ns.values():
        for g in (vars(f).values() if isinstance(f, type) else (f,)):
            g = getattr(g, "__wrapped__", getattr(g, "__func__", g))
            if isinstance(g, types.FunctionType) and g.__globals__ is ns: lit(g.__code__)
    return sorted(out)
ok("le lecteur se suffit à lui-même", not orphelins(), orphelins())
def doubles():
    """Les noms que deux morceaux du lecteur définissent : mis bout à bout, le second prend la place du premier. Seul _drop le fait exprès"""
    import ast, collections; n = collections.Counter(q.name for q in ast.parse(sans_kit.source()).body if isinstance(q, (ast.FunctionDef, ast.ClassDef)))
    return sorted(k for k, v in n.items() if v > 1 and k != "_drop")
ok("aucun morceau du lecteur n'en écrase un autre", not doubles(), doubles())
ok("cochée au départ", P.reader is True and sans_kit.wished())
try:
    for cas in ("modes", "modes_et_effets_haut"):
        bpy.ops.wm.read_homefile(); K.monte(cas); vu = rend(f"{D}/{cas}_kit.png"); R = {}
        for choix in (True, False, True):
            P.reader = choix; n = f"{cas}_{'oui' if choix else 'non'}"; bpy.ops.wm.save_as_mainfile(filepath=f"{D}/{n}.blend", copy=True)
            ok(f"{n} : rien ne reste dans le projet ouvert", not [t for t in bpy.data.texts if t.name.startswith(sans_kit.TEXT)] and not any({lecteur.FLAG, lecteur.ROOT} & set(s.keys()) for s in bpy.data.scenes))
        for choix in (True, False):
            n = f"{cas}_{'oui' if choix else 'non'}"; r = R[choix] = nu(n)
            if not r: continue
            d = float(np.abs(image(f"{D}/{n}_nu.png") - vu).max(1).mean() * 255); ok(f"{n} : rendu juste sans le kit", d < .5, round(d, 3)); ok(f"{n} : les modes sont approchés dans la vue", r["False"]["approche"] and r["False"]["matieres"] > 0, r["False"]["matieres"])
        if R[True] and R[False]:
            a, b = R[True], R[False]
            if fusion.LIVE: ok(cas + " cochée : le lecteur part avec le projet, et Blender demande avant de le lancer", a["False"]["avertit"] and not a["True"]["avertit"] and len(a["False"]["textes"]) == 1 and len(a["False"]["scripts"]) >= 1, a["False"])
            else: ok(cas + " cochée, avant Blender 5.3 : la vue ne sait pas fondre, le lecteur ne part pas", not any(a[k][q] for k in a for q in ("avertit", "textes", "scripts")), a["False"])
            ok(cas + " décochée : ni script, ni texte, ni avertissement", not any(b[k][q] for k in b for q in ("avertit", "textes", "scripts")), b["False"])
            t = [os.path.getsize(f"{D}/{cas}_{q}.blend") // 1024 for q in ("oui", "non")]; ok(cas + " : le fichier est plus léger sans le lecteur", t[1] <= t[0], t) if fusion.LIVE else ok(cas + ", avant Blender 5.3 : pas de lecteur, donc le même poids", abs(t[1] - t[0]) <= 2, t)
    # un fichier fait avec la case, rouvert dans le kit puis enregistré sans
    bpy.ops.wm.open_mainfile(filepath=f"{D}/modes_oui.blend"); P = bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences; P.reader = False; bpy.ops.wm.save_as_mainfile(filepath=f"{D}/repris.blend"); r = nu("repris")
    ok("décochée après coup : l'enregistrement suivant n'a plus de lecteur", r and not r["False"]["avertit"] and not r["False"]["textes"] and not r["False"]["scripts"], r and r["False"])
finally: bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences.reader = avant
print("FIN")
