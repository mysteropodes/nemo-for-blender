"""Un rendu par effet, comparé au même calque sans effet. Planche dans AK_OUT/effets.png (ffmpeg)."""
import bpy, os, sys, time, traceback
OUT = os.environ["AK_OUT"]; bad = 0; PART = os.environ.get("PARTIE") or "TEXT,ELLIPSE,IMG,piles"        # par morceaux : d'un bloc, une demi-heure sans carte graphique
def ok(n, c, d=""):
    global bad; bad += not c; print("RESULTAT", "ok   " if c else "ECHEC", n, d if not c else "")
def vite(n, c, d=""):
    """Une mesure de temps : sans carte graphique (machines de GitHub), un dépassement ne dit rien du kit. Il se compte à part"""
    if c: return
    if os.environ.get("CI"): print("A PART", n, "| trop lent ici, sans carte graphique :", d, flush=True)
    else: ok(n, c, d)
from bl_ext.user_default.nemo_kit import fx, blending
import numpy as np
bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=4, comp_name="E", color=(.03, .03, .08)); sc = bpy.context.scene
sc.frame_set(1)                                         # à 0, « Briser en morceaux » n'a pas encore commencé
r = sc.render; r.resolution_percentage = 25; sc.eevee.taa_render_samples = 4 if os.environ.get("CI") else 24
img = bpy.data.images.new("damier", 960, 540); a = np.zeros((540, 960, 4), np.float32); a[..., 3] = 1
yy, xx = np.mgrid[0:540, 0:960]; c = ((yy // 60 + xx // 60) % 2).astype(bool); a[c] = (1, .8, .2, 1); a[~c] = (.1, .3, .7, 1); img.pixels.foreach_set(a.ravel()); img.filepath_raw = OUT + "/damier.png"; img.file_format = "PNG"; img.save()
def efface():
    for o in list(sc.objects):
        if o.type != "CAMERA": bpy.data.objects.remove(o)
def calque(k):
    if k == "IMG":
        from bl_ext.user_default.nemo_kit.footage import add_image
        o = add_image(bpy.context, OUT + "/damier.png") or bpy.context.object
        return bpy.context.object
    bpy.ops.nemo_kit.add_layer(kind=k, color=(.1, .5, .9)); o = bpy.context.object
    if k == "TEXT": o.data.body = "After"; o.scale = (1.8, 1.8, 1)
    return o
def rendu(nom):
    r.filepath = OUT + "/" + nom + ".png"; t = time.time(); bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(r.filepath); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); return p.reshape(-1, 4), time.time() - t
VAL = {"ecrire": {"fin": 50}, "encre": {"fin": 18}, "progressif": {"largeur": 10, "fondu": 40}, "mixer": {"rr": 0, "rb": 100}, "brule": {"fin": 50}, "speed": {"dedans": 60}, "stars": {"ecart": 30, "taille": 14}, "ripple": {"hauteur": 60}, "boil": {"quantite": 16}, "inner": {"opacite": 100, "distance": 40, "lissage": 40}, "haze": {"quantite": 40}, "balance": {"sb": 90, "mr": 60}, "ondes": {"ecart": 30, "largeur": 12}, "maille": {"points": (0, 0, 0, 0, 60, -80) * 5 + (0, 0)}, "trim": {"fin": 50}, "twirl": {"angle": 200}, "expo": {"expo": -2}, "stores": {"fin": 50}, "grain": {"quantite": 80}, "pin": {"hgx": 200, "hgy": 100}, "grille": {"l": 60, "h": 60}, "corner": {"rayon": 80}, "rope": {"gravite": 400}, "texte": {"t_y": 60},
       "transfo": {"rot": 20, "skew": 30}, "gwipe": {"fin": 75}, "iris": {"rayon": 120}, "blocks": {"fin": 50}, "cards": {"fin": 50}, "luma": {"noir": 240}, "sansnoir": {"noir": 50}, "swap": {"c1": (.1, .5, .9, 1), "tol": 40}, "bend": {"force": 90}, "bezier": {"hgy": -200, "bdy": 150}, "particles": {"depart": -1, "debit": 400, "taille": 30}}
# sans autre calque, sans mouvement ou sans réglage, ceux-ci ne doivent rien changer ; leurs effets sont mesurés dans t_effets2, t_traces, t_turn, t_texte, t_manques_lot, t_effets_09, t_effets_nemo ; le feu, qui ne montre rien avant son calcul, dans t_feu
NEUTRES = {"slider", "angle", "color", "check", "point", "layer", "point3", "menu", "integer", "string", "array", "object", "matrix", "follow", "boole", "disp", "echo", "poster", "curves", "chemin", "lut", "couche", "feu"}
noms = []
for k in [k for k in ("TEXT", "ELLIPSE", "IMG") if k in PART]:
    efface(); calque(k); ref, _ = rendu(f"{k}_0"); noms.append(f"{k}_0")
    for kind, (label, _c, on, qs) in fx.FX.items():
        if k != "TEXT" and ("I" if k == "IMG" else "F") not in on or k == "TEXT" and not ({"F", "A"} & set(on)): continue
        if os.environ.get("AK_SEUL") and kind not in os.environ["AK_SEUL"].split(","): continue
        efface(); o = calque(k)
        try:
            if k == "TEXT" and "F" not in on and "A" in on and "I" in on: bpy.ops.nemo_kit.add_layer(kind="ADJUST")
            st = bpy.ops.nemo_kit.fx_add(kind=kind); o = bpy.context.object
            if not fx.stack(o): print("REFUSE", kind, k); continue      # la commande l'a dit elle-même : pas pour ce type de calque
            if kind == "texte": bpy.ops.nemo_kit.animator(do="PROP", i=1, key="t_y")      # d'abord ajouter la propriété, comme dans After
            for q in qs:
                if q[0] in VAL.get(kind, {}): fx.set_param(o, 1, q, VAL[kind][q[0]])
                # des valeurs neutres par défaut ne se verraient pas
                if q[0] in ("teinte",): fx.set_param(o, 1, q, 120)
                if kind == "bright" and q[0] == "lum": fx.set_param(o, 1, q, 40)
                v = {"wipe": {"fin": 40, "doux": 10}, "radial": {"fin": 40}, "levels": {"ib": 60, "gamma": 2}, "mask": {"ext": 30, "doux": 20}, "key": {"couleur": (1, .8, .2, 1)}, "dblur": {"rayon": 80, "angle": 90}, "repeat": {"rot": 15, "ech": 80}}.get(kind, {})
                if q[0] in v: fx.set_param(o, 1, q, v[q[0]])
                if kind == "stroke" and q[0] == "fin" and k == "ELLIPSE": fx.set_param(o, 1, q, 70)
            bpy.context.view_layer.update(); p, t = rendu(f"{k}_{kind}"); noms.append(f"{k}_{kind}")
            d = float(np.abs(p - ref).mean()); ok(f"{label} sur {k} : rien sans réglage", d < 5e-5, d) if kind in NEUTRES else ok(f"{label} sur {k} : un rond n'a rien à montrer", d < 1e-4, d) if k == "ELLIPSE" and kind in ("twirl", "corner", "angles", "mirror", "kaleido", "forme") else ok(f"{label} sur {k} : une couleur vive n'a pas de noir à perdre", d < 5e-4, d) if kind == "sansnoir" and k != "IMG" else ok(f"{label} sur {k}", d > (.0001 if kind in ('shadow', 'rope') else .0005 if kind == 'grille' else .0008), round(d, 5)); vite(f"{label} sur {k} : rendu en moins de 12 s", t < 12, round(t, 1))
            i = fx.stack(o)[0][0]; bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=i)
            if kind in ("shadow", "hue", "blur", "turb", "vignette"):
                p, _ = rendu("retour"); ok(f"  {label} retire : image d'origine", float(np.abs(p - ref).max()) < .02 or float(np.abs(p - ref).mean()) < 1e-4, float(np.abs(p - ref).mean()))
        except Exception: traceback.print_exc(); ok(label, False, "exception")
for k in ("TEXT", "ELLIPSE", "IMG") if "piles" in PART else ():           # les piles que l'on fait vraiment
    for nom, pile in (("ombre+lueur", "glow shadow"), ("tout", "turb stroke shadow blur"), ("contour seul", "stroke shadow")):
        efface(); bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.9, .9, .2)); q = bpy.context.object; q.scale = (.7, .7, 1); o = calque(k)
        for kind in pile.split(): bpy.ops.nemo_kit.fx_add(kind=kind)
        if nom == "contour seul": o["fx1_fond"] = 0.0; o.update_tag()
        rendu(f"{k}_{nom.replace(' ', '_')}"); noms.append(f"{k}_{nom.replace(' ', '_')}")
if "piles" in PART:
    efface(); calque("TEXT"); sc.frame_set(5); ref, _ = rendu("cadre_0"); bpy.ops.nemo_kit.fx_add(kind="invert"); o = bpy.context.object
    bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.fx_add(kind="vignette"); a = bpy.context.object; avec, _ = rendu("cadre_1")
    a.ak_entree, a.ak_sortie, a.ak_duree = 10, 20, True
    for f, dedans in ((5, False), (10, True), (20, True), (21, False)):
        sc.frame_set(f); p, _ = rendu("cadre_f"); d = float(np.abs(p - avec).mean()); ok(f"calque d'effets a l'image {f} : {'actif' if dedans else 'eteint'}", (d < 1e-4) == dedans, d)
    a["fx1_quantite"] = 100.0; a.update_tag(); sc.frame_set(12); p, _ = rendu("cadre_f"); ok("ses reglages pilotent le composite", float(np.abs(p - avec).mean()) > .001)
open(OUT + "/liste.txt", "w").write("\n".join(noms)); print("BILAN", bad)
