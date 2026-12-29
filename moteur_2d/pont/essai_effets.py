"""Ce que le moteur garde d'une image à l'autre : blender -b fx.blend --python essai_effets.py -- <bibliothèque>. Le projet vient de banc_effets.py ; une largeur de 640 suffit.
Avancer, reculer ou rouvrir la compo doit donner la même image ; fermer doit rendre le projet comme il était ; ce qui n'est pas su doit se dire."""
import importlib
import os
import sys
import numpy as np
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import du_kit  # noqa: F401 — avant les modules du moteur
import lit_compo
import lit_instants
import moteur
import refus

KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
fx, mattes = (importlib.import_module(f"{KIT}.{n}") for n in ("fx", "mattes"))
bon = []


def ok(nom, vrai, dit=""):
    bon.append(bool(vrai))
    print(f"BANC {'ok' if vrai else 'ECHEC'} {nom} {dit}", flush=True)


def dessine(c, m, f):
    return lit_instants.dessine(c, m, f).astype(int)


def ouvre(s):
    c = lit_compo.ouvre(s)
    m = moteur.Moteur(sys.argv[-1], c.largeur, c.hauteur)
    m.fond(*c.fond)
    return c, m


def seule(s, f):
    """L'image d'une compo ouverte exprès, à cet endroit de la timeline"""
    s.frame_set(f)
    c, m = ouvre(s)
    with c, m:
        return dessine(c, m, f)


def suite(s, nom, images):
    s.frame_set(images[0])
    c, m = ouvre(s)
    with c, m:
        vues = {f: dessine(c, m, f) for f in images}
    e = {f: int(np.abs(vues[f] - seule(s, f)).max()) for f in images}
    ok(nom, max(e.values()) <= 1, e)
    return vues


def refuse(s, nom, mot):
    try:
        lit_compo.ouvre(s).ferme()
        ok(nom, False, "accepté")
    except refus.Refus as e:
        ok(nom, mot in str(e), e)


def montre(o, a, b):
    """Ce calque ne se voit que de l'image a à l'image b"""
    for f, cache in ((1, True), (a, False), (b + 1, True)):
        for k in ("hide_render", "hide_viewport"):
            setattr(o, k, cache)
            o.keyframe_insert(k, frame=f)


def etat():
    return [(o.name, m.name, m.show_viewport) for o in bpy.data.objects for m in o.modifiers], [(o.name, o.hide_viewport) for o in bpy.data.objects], len(bpy.data.objects)


PART = os.environ.get("COMPOS")                         # pour partager l'essai entre plusieurs Blender : le début des noms des compos à voir, ou « cas » pour la suite seule ; sans rien, tout
for s in [s for s in bpy.data.scenes if s.get("ak_compo") and (not PART or s.name.startswith(tuple(PART.split(","))))]:
    bpy.context.window_manager.windows[0].scene = s
    s.frame_set(1)
    avant = etat()
    suite(s, f"{s.name} : avancer, reculer, rouvrir", (1, 70, 30, 31))
    s.frame_set(1)
    ok(f"{s.name} : le projet est rendu comme il était", etat() == avant)
if PART and PART != "cas":
    print("RESULTAT", "ok" if all(bon) else "ECHEC", flush=True)
    sys.exit(not all(bon))

s = bpy.data.scenes["f_contours"]
bpy.context.window_manager.windows[0].scene = s
o = next(o for o in s.objects if o.get("ak_calque") and any(q[1] == "trim" for q in refus.kit("fx_pile").stack(o)))
montre(o, 40, 80)
v = suite(s, "un tracé animé qui n'apparaît qu'en route", (1, 45, 70, 90, 50))
ok("il se voit entre ses deux clés, et pas avant", np.abs(v[45] - v[1]).max() > 60)
s = bpy.data.scenes["a_halos"]
bpy.context.window_manager.windows[0].scene = s
o = next(o for o in s.objects if any(q[1] == "blur" for q in refus.kit("fx_pile").stack(o)))
o["fx1_qualite"] = 0.0
refuse(s, "un flou d'un ancien projet se refuse", "ancien projet")
o["fx1_qualite"] = 1.0
s = bpy.data.scenes["d_masques"]
bpy.context.window_manager.windows[0].scene = s
x = next(q.obj for o in s.objects for q in o.ak_mattes if q.obj and q.obj.type == "CURVE" and not q.dessin)
fx.add(bpy.context, x, "wave")
x["fx1_hauteur"] = 10.0
x.keyframe_insert('["fx1_hauteur"]', frame=1)
x["fx1_hauteur"] = 60.0
x.keyframe_insert('["fx1_hauteur"]', frame=80)
v = suite(s, "un cache dont l'effet est animé ne dépend pas du chemin", (1, 80, 40))
ok("ce qu'il découpe change avec lui", np.abs(v[80] - v[1]).max() > 60)
s = bpy.data.scenes["n_caches"]
bpy.context.window_manager.windows[0].scene = s
v = suite(s, "des caches qui bougent, tordus ou découpés eux-mêmes", (1, 90, 45))
ok("ils bougent", np.abs(v[90] - v[1]).max() > 60)
s = bpy.data.scenes["o_blocs"]
bpy.context.window_manager.windows[0].scene = s
v = suite(s, "des dossiers composés d'un bloc", (1, 90, 45))
ok("l'opacité animée d'un dossier se voit", np.abs(v[90] - v[1]).max() > 60)
k = next(o for o in s.objects if o.get("ak_bloc") and not o.animation_data)
k["ak_opacite"] = 0.0
avec = seule(s, 1)
c = next(c for c in s.collection.children_recursive if c.get("ak_ctl") == k)
for o in c.objects:
    o["ak_visible"], o.hide_render = 0, True
ok("un dossier à 0 % ne laisse rien, comme s'il était masqué", np.abs(avec - seule(s, 1)).max() == 0 and np.abs(avec - v[1]).max() > 60)
s = bpy.data.scenes["p_reglages"]
bpy.context.window_manager.windows[0].scene = s
groupes = len(bpy.data.node_groups)
v = suite(s, "des calques d'effets", (1, 90, 45))
ok("leurs réglages animés se voient, et rien ne reste dans le projet", np.abs(v[90] - v[1]).max() > 60 and len(bpy.data.node_groups) == groupes)
A = [o for o in s.objects if "ak_adjust" in o]
for o in A:
    o["ak_opacite"] = 0.0
sans = seule(s, 90)
for o in A:
    bpy.data.objects.remove(o)
ok("à 0 %, l'image est celle d'une compo qui n'en a pas", len(A) == 2 and np.abs(sans - seule(s, 90)).max() == 0)
with bpy.context.temp_override():
    bpy.ops.nemo_kit.add_layer(kind="ADJUST")
fx.add(bpy.context, bpy.context.object, "choke")
groupes = len(bpy.data.node_groups)
refuse(s, "un effet que l'essai ne sait pas faire sur un calque d'effets se refuse", "ne calcule pas")
ok("un refus ne laisse rien non plus", len(bpy.data.node_groups) == groupes)
s = bpy.data.scenes["i_mouvement"]
bpy.context.window_manager.windows[0].scene = s
v = suite(s, "le flou de mouvement ne dépend pas du chemin", (5, 12))
s.render.use_motion_blur = False
ok("il se voit, et s'éteint avec le réglage de la compo", np.abs(seule(s, 5) - v[5]).max() > 60)
s = bpy.data.scenes["j_videos"]
bpy.context.window_manager.windows[0].scene = s
film = len(bpy.data.images)
v = suite(s, "la vidéo avance avec la compo", (5, 6, 40))
ok("elle bouge, et l'essai ne laisse aucune image dans le projet", np.abs(v[6] - v[5]).max() > 60 and len(bpy.data.images) == film)
print("RESULTAT", "ok" if all(bon) else "ECHEC", flush=True)
sys.exit(not all(bon))
