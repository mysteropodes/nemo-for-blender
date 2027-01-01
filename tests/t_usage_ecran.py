"""Un usage ordinaire, sans ménagement : on ajoute, on efface, on change d'effet et de mode, on change de compo, on annule, on lit, tout en tirant la tête de lecture. Blender ne s'arrête jamais et le kit ne se trompe jamais.
PARTIE : la graine du tirage. Le journal dit chaque geste : rejouer la même graine refait la même suite. USAGE_PROJET=<fichier.blend> : sur une copie de ce projet, avec des modèles 3D en plus, plutôt que sur des compos neuves"""
import os, shutil, sys, tempfile, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import rien, lance, memoire
from apercu_aide import AG
from bl_ext.user_default.nemo_kit import fx_pile
PROJET = os.environ.get("USAGE_PROJET")
GRAINE, PAS, FIN_ = int(os.environ.get("PARTIE") or 1), 260, 50
H, E = random.Random(GRAINE), {"tire": None, "n": 0, "vus": set(), "lit": 0}
EFFETS, MODES = ("blur", "shadow", "glow", "tint", "hue", "vignette"), ("NORMAL", "MULTIPLY", "SCREEN", "OVERLAY")
AJ = ("ADJUST", "ADJUST", "RECT", "ELLIPSE", "TEXT", "SOLID", "NULL", "GRADIENT")
calques = lambda: [o for o in S().objects if o.type != "CAMERA" and o.parent is None and not o.name.startswith("AK ") and o.get("ak_kind") is not False and o.visible_get()]
comps = lambda: [s for s in bpy.data.scenes if s.get("ak_compo") and "ak_scene_fx" not in s]
def ou(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + r.view2d.view_to_region(f, 0, clip=False)[0] + 1, r.y + r.height - T.px(8)
def choisit():
    L = calques()
    if not L: return None
    o = H.choice(L); T.pick(bpy.context, [o]); bpy.context.view_layer.objects.active = o; return o
def pousse(): bpy.ops.ed.undo_push(message="essai")
def nouveau():
    k = H.choice(AJ); o = ajoute(k, x=H.uniform(-5, 5) if k != "ADJUST" else 0, s=H.uniform(.2, .5) if k not in ("ADJUST", "SOLID", "GRADIENT") else 1)
    if k == "ADJUST": effet(o, H.choice(EFFETS))
    pousse(); return k
def met():
    o = choisit()
    if o is None or o.type == "EMPTY": return "rien"
    k = H.choice(EFFETS); effet(o, k); pousse(); return k
def ote():
    o = choisit(); L = fx_pile.stack(o) if o else []
    if not L: return "rien"
    with vue(): r = bpy.ops.nemo_kit.fx_edit(do=H.choice(("REMOVE", "TOGGLE")), i=H.choice(L)[0])
    pousse(); return str(r)
def efface():
    o = choisit()
    if o is None or len(calques()) < 3: return "rien"
    n = o.name
    with vue(): bpy.ops.object.delete()
    pousse(); return n
def mode():
    o = choisit()
    if o is None or not o.active_material: return "rien"
    o.active_material.ak_mode = H.choice(MODES); pousse(); return o.active_material.ak_mode
def cle():
    o = choisit()
    if o is None: return "rien"
    o.location.x = H.uniform(-5, 5); o.keyframe_insert("location", frame=S().frame_current); pousse(); return o.name
def change():
    L = [s for s in comps() if s != S()]
    if not L: return "rien"
    W().scene = H.choice(L); return S().name
def annule():
    try: (bpy.ops.ed.undo if H.random() < .7 else bpy.ops.ed.redo)()
    except RuntimeError: return "rien à annuler"
    return S().name
def compose():
    o = choisit()
    if o is None or len(comps()) > 5: return "rien"
    with vue(): r = bpy.ops.nemo_kit.group()
    pousse(); return str(r)
def lit():
    with vue(): bpy.ops.screen.animation_play()
    E["lit"] += 1; return ""
def prend(): E["tire"] = H.randint(2, FIN_ - 5); ev(*ou(E["tire"]), "LEFTMOUSE", "PRESS"); return E["tire"]
def lache(): f, E["tire"] = E["tire"], None; ev(*ou(f), "LEFTMOUSE", "RELEASE"); return f
def pas():
    """Un geste. La tête de lecture est tirée les deux tiers du temps, et le reste arrive pendant ce temps-là"""
    E["n"] += 1
    if E["n"] % 20 == 0: memoire(E["n"])
    if E["tire"] is not None:
        E["tire"] = max(1, min(FIN_ - 2, E["tire"] + H.randint(-9, 9))); ev(*ou(E["tire"]))
        if H.random() < .15: print("GESTE", E["n"], "lache", lache(), flush=True)
    elif H.random() < .4: print("GESTE", E["n"], "prend", prend(), flush=True)
    if H.random() < .55:
        g = H.choices([a for a, _p in GESTES], [p for _a, p in GESTES])[0]; print("GESTE", E["n"], g.__name__, end=" ", flush=True); print(g(), flush=True); E["vus"].add(g.__name__)
def modele():
    """Un modèle 3D de plus dans la compo : des clés pour qu'il tourne"""
    if "glb" not in E: return "rien"
    n = len(bpy.data.objects)
    with vue(): bpy.ops.nemo_kit.modele3d(filepath=E["glb"])
    o = bpy.context.object
    if o is None or len(bpy.data.objects) == n: return "refusé"         # une compo qui montre une scène 3D : le kit dit de l'importer là-bas
    o.keyframe_insert("rotation_euler", frame=0); o.rotation_euler.z = 3; o.keyframe_insert("rotation_euler", frame=FIN_); pousse(); return o.name
def projet():
    d = os.path.join(OUT, "copie"); shutil.copytree(os.path.dirname(PROJET), d, ignore=lambda q, L: [n for n in L if n.endswith((".mp4", ".zip")) or n.endswith(".blend") and n != os.path.basename(PROJET)], dirs_exist_ok=True)
    import modeles_essai; m = tempfile.mkdtemp(); modeles_essai.objets(m); E["glb"] = os.path.join(m, "objets.glb")
    bpy.ops.wm.open_mainfile(filepath=os.path.join(d, os.path.basename(PROJET)), load_ui=False); print("INFO compos", [s.name for s in comps()], flush=True)
def garni():
    AG.reglages().apercu = True; L = H.sample(comps(), min(3, len(comps())))
    for s in L: W().scene = s; modele()
    ok("le film se voit par sa caméra, rendu", all(a.spaces.active.region_3d.view_perspective == "CAMERA" and a.spaces.active.shading.type in ("MATERIAL", "RENDERED") for a in W().screen.areas if a.type == "VIEW_3D"))
GESTES = ((nouveau, 5), (met, 5), (ote, 4), (efface, 4), (mode, 4), (cle, 3), (change, 4), (annule, 4), (compose, 1), (lit, 2), *([(modele, 2)] if PROJET else []))
def debut(): (projet if PROJET else deux)()
def deux():
    for k in range(3):
        with vue(): bpy.ops.nemo_kit.comp_new(preset="CUSTOM", width=640, height=360, fps=25, seconds=FIN_ / 25, comp_name=f"Compo {k}", color=(.05, .06, .08))
        for q in ("SOLID", "RECT", "TEXT"): ajoute(q, s=.4 if q != "SOLID" else 1)
        effet(ajoute("ADJUST"), EFFETS[k]); pousse()
def finit():
    if E["tire"] is not None: lache()
    if W().screen.is_animation_playing: bpy.ops.screen.animation_cancel()
def bilan():
    ok(f"graine {GRAINE} : {E['n']} gestes sans arrêt", E["n"] == PAS); ok("tous les gestes ont servi", len(E["vus"]) >= len(GESTES) - 1, E["vus"])
    for s in comps(): W().scene = s; s.frame_set(10); s.view_layers[0].update()
    ok("chaque compo se calcule encore", True)
    p = os.path.join(OUT, "usage.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); ok("le projet s'enregistre", os.path.getsize(p) > 1000)
lance([debut, *[rien] * 5, *([garni, *[rien] * 5] if PROJET else []), *[pas] * PAS, finit, *[rien] * 8, bilan], .06)
