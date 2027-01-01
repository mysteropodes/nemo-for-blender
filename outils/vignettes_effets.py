"""Fabrique les vignettes de la liste d'effets : chaque effet, posé par le kit lui-même sur la même image, la même forme ou le même texte, puis rendu.
Dans Blender : AK_VIGN=<dossier> [AK_SEUL=blur,glow] Blender -b --python outils/vignettes_effets.py ; puis python3 outils/planche_effets.py <dossier>"""
import math, os, sys, wave
import bpy, numpy as np
from bl_ext.user_default.nemo_kit import curves, fx, fx_pile
OUT, SEUL = os.environ["AK_VIGN"], os.environ.get("AK_SEUL", "").split(",")
C, W, H = bpy.context, 960, 540
NUIT, BLEU, CLAIR = (.012, .014, .03), (.075, .12, .42), (.55, .62, .85)
CORAIL, MENTHE, JAUNE = (1, .23, .12), (.12, .75, .55), (1, .62, .12)


def paysage():
    """L'image d'essai : un coucher de soleil sur des collines"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    t = (y / H)[..., None]                              # 0 en bas
    a = np.array((1, .55, .36)) * (1 - t) + np.array((.27, .2, .55)) * t
    d = np.hypot(x - 610, y - 250)
    a = np.where((d < 78)[..., None], (1, .9, .62), a + np.exp(-(np.maximum(d - 78, 0) / 90))[..., None] * (.28, .2, .05))
    for base, amp, long, ph, c in ((215, 46, 210, .4, (.62, .3, .5)), (150, 40, 150, 2.1, (.36, .2, .48)), (82, 30, 230, 4.0, (.16, .12, .33))):
        a = np.where((y < base + amp * np.sin(x / long + ph) + amp * .4 * np.sin(x / long * 2.7 + ph))[..., None], c, a)
    p = np.ones((H, W, 4), np.float32); p[..., :3] = np.clip(a, 0, 1)
    ecrit("paysage", p)


def ecrit(nom, p):
    i = bpy.data.images.new(nom, p.shape[1], p.shape[0]); i.pixels.foreach_set(p.ravel()); i.filepath_raw = f"{OUT}/{nom}.png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)


def son():
    t = np.arange(22050 * 2) / 22050; v = sum(np.sin(2 * math.pi * f * t) * k for f, k in ((110, .5), (330, .3), (880, .22), (1760, .16), (3300, .12), (5200, .08))) * (.6 + .4 * np.sin(t * 9))
    with wave.open(OUT + "/son.wav", "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(22050); f.writeframes((v / abs(v).max() * 30000).astype("<i2").tobytes())


p = np.ones((H, W, 4), np.float32); y, x = np.mgrid[0:H, 0:W]; p[..., :3] = (.5 + .5 * np.sin(x / 34) * np.sin(y / 34))[..., None]; ecrit("bosses", p)
paysage(); son(); rng = np.random.default_rng(3)
u = np.linspace(0, 1, 8, dtype=np.float32)
with open(OUT + "/froid.cube", "w") as f: f.write("LUT_3D_SIZE 8\n" + "\n".join(f"{r * .55 + g * .1:.4f} {g * .8 + .12:.4f} {min(1, b * .75 + .3):.4f}" for b in u for g in u for r in u))
bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=4, comp_name="V", color=NUIT); S = C.scene
r = S.render; r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 60; S.eevee.taa_render_samples = 24
r.image_settings.file_format = "PNG"


def pose(k, c=CORAIL, nom=None):
    if k == "img":
        from bl_ext.user_default.nemo_kit.footage import add_image
        add_image(C, OUT + "/paysage.png"); return C.object
    if k == "star":
        o = pose("RECT", c); bpy.ops.nemo_kit.fx_add(kind="forme"); regle(o, "forme", dict(largeur=330, hauteur=330, creux=50, rond=12)); return o
    bpy.ops.nemo_kit.add_layer(kind=k, color=c); o = C.object
    if k == "TEXT": o.data.body = nom or "Aa"
    return o


def regle(o, kind, V):
    i = next(n for n, k, _on in reversed(fx.stack(o)) if k == kind)
    for q in fx.FX[kind][3]:
        if q[0] in V: fx.set_param(o, i, q, V[q[0]])
    return i


def taille(o, px):
    """À cette hauteur en pixels dans la compo"""
    C.view_layer.update(); h = max(o.dimensions[:2]) * 100; o.scale = [s * px / h for s in o.scale]


SQ, EL, TX, ST, IM = "RECT", "ELLIPSE", "TEXT", "star", "img"
J4 = dict(a=(1, .2, .12, 1), b=(1, .7, .1, 1), c=(.1, .3, 1, 1), d=(.6, .1, .8, 1))
# effet → (ce qu'on pose, réglages, fond)
CAS = {
    "boite": (TX, {}), "souligne": (TX, dict(epais=11, ecart=13)), "ecrire": (TX, dict(fin=64, reperes=2)), "frappe": (TX, dict(couleur=(1, .23, .12, 1), part=100, epais=10, rythme=.9)), "vertical": (TX, {}),
    "blur": (IM, dict(rayon=26)), "dblur": (IM, dict(rayon=110, angle=90)), "rblur": (IM, dict(zoom=45, x=130, y=20)), "sharp": (IM, dict(total=100)),
    "hue": (IM, dict(teinte=150)), "bright": (IM, dict(lum=25, con=70)), "tint": (IM, dict(noir=(.02, .03, .2, 1), blanc=(1, .75, .45, 1))), "levels": (IM, dict(ib=70, iw=190)), "curves": (IM, {}), "expo": (IM, dict(expo=1.3)),
    "tri": (IM, dict(clair=(1, .9, .6, 1), moyen=(.9, .15, .25, 1), fonce=(.03, .05, .25, 1))), "bw": (IM, {}), "vib": (IM, dict(vib=100, sat=40)), "swap": (IM, dict(c1=(1, .5, .3, 1), c2=(.1, .75, .7, 1), tol=45, doux=30)),
    "lut": (IM, dict(fichier=OUT + "/froid.cube")), "photo": (IM, dict(couleur=(1, .35, .03, 1), densite=80)), "balance": (IM, dict(sb=80, mr=-50, mb=50, cr=60)),
    "fractal": (IM, dict(taille=130, con=150)), "grain": (IM, dict(quantite=70)), "invert": (IM, {}), "mask": (ST, dict(doux=70)), "luma": (IM, dict(noir=150, dn=30), BLEU), "sansnoir": (IM, dict(noir=48), MENTHE), "choke": (ST, dict(quantite=-26, doux=18), BLEU), "couche": (IM, dict(opacite=60)),
    "turb": (SQ, dict(quantite=60, taille=70)), "wave": (IM, dict(hauteur=26, largeur=170)), "twirl": (IM, dict(angle=190, rayon=300, x=110)), "bulge": (IM, dict(hauteur=170, rayon=230, x=130, y=20)), "aberration": (TX, dict(quantite=90)),
    "pin": (IM, dict(hgx=190, hgy=90, bgx=60, bgy=-70, hdx=-60, hdy=-10, bdx=-110)), "disp": (IM, dict(x=130, y=60)), "transfo": (IM, dict(sx=62, sy=62, rot=-14, skew=16)), "warp": (IM, dict(style=7, force=60)), "mirror": (IM, dict(y=30, angle=90)),
    "bend": (IM, dict(force=70)), "polar": (IM, {}), "lens": (IM, dict(force=100, cadre=0)), "haze": (IM, dict(quantite=34, taille=50)), "maille": (IM, {}), "bezier": (IM, dict(h1y=-170, h2y=130, b1y=-120, b2y=120, g1x=90, d2x=-90)),
    "trim": (SQ, dict(debut=8, fin=68)), "boole": (SQ, dict(mode=1)), "corner": (SQ, dict(rayon=110)), "offset": (ST, dict(quantite=34)), "pucker": (SQ, dict(quantite=75)), "zigzag": (EL, dict(taille=24, cretes=5)), "follow": (EL, {}), "forme": (SQ, dict(largeur=350, hauteur=350, creux=45)),
    "stroke": (ST, dict(largeur=26, couleur=(1, 1, 1, 1))), "fill": (IM, dict(couleur=(1, .23, .12, 1), opacite=70)), "ramp": (SQ, dict(a=J4["a"], b=J4["d"], angle=90)), "quatre": (SQ, J4), "grille": (SQ, dict(largeur=70, hauteur=70, bord=7, couleur=(1, 1, 1, 1))), "damier": (SQ, dict(largeur=70, hauteur=70, couleur=(1, 1, 1, 1))),
    "cloneur": (EL, dict(dispo=4, n=90, rayon=235, ech=10, pech=170, ordre=2, etal=70, rebond=40, teinte=2, couleur=J4["a"], couleur2=J4["b"])),
    "camembert": (EL, dict(depart=20, ouvre=80, trou=52, parts=5, ecart=9, rond=8)), "angles": (SQ, dict(hg=170, hd=0, bd=170, bg=0)),
    "repeat": (ST, dict(n=5, x=170, y=0, ech=74, rot=16)), "effector": (EL, {}), "tube": (SQ, dict(genre=1, largeur=56, fond=0)), "rramp": (SQ, dict(a=J4["b"], b=J4["a"], rayon=230)), "sweep": (TX, dict(largeur=110, x=20, force=230)), "flare": (IM, dict(x=130, y=-20, taille=500, force=130)),
    "bolt": (IM, dict(dx=-420, dy=-120, fx=420, fy=130, largeur=9, agit=110)), "rays": (TX, dict(longueur=70, seuil=10, force=160)), "spectrum": (SQ, dict(ax=-400, bx=400, bandes=26, haut=320, ep=18, couleur=J4["a"], couleur2=J4["b"])),
    "scope": (SQ, dict(ax=-400, bx=400, haut=260, ep=8, couleur=J4["b"], couleur2=J4["a"])), "ondes": (SQ, dict(couleur=(1, .5, .2, 1), ecart=60, largeur=16, fin=3, portee=430)), "reseau": (IM, dict(n=120, lien=130, taille=12, epais=3)), "caustic": (SQ, {}),
    "degrade": (SQ, dict(c1=J4["c"], c2=J4["a"], c3=J4["b"], p2=50)), "key": (IM, dict(couleur=(1, .52, .33, 1), tol=40, doux=20), MENTHE), "shadow": (ST, dict(opacite=75, distance=44, lissage=30), CLAIR), "extrude": (TX, dict(profondeur=60, ombre=(.3, .03, .02, 1))),
    "rope": (EL, dict(mou=150)), "shatter": (IM, dict(depart=-.55, taille=90, force=420)), "particles": (EL, dict(depart=-2, debit=70, taille=34, taille2=8, elan=260, cone=360, fond=0, couleur=J4["b"], couleur2=J4["a"])), "grains": (EL, {}),
    "glow": (ST, dict(rayon=130, force=190, seuil=0, couleur=(1, .45, .2, 1))), "vignette": (IM, dict(quantite=100, taille=34)), "mosaic": (IM, dict(h=24, v=13)), "rough": (ST, dict(bord=44, taille=34)), "seuil": (IM, dict(niveau=140)), "postcol": (IM, dict(niveaux=4)),
    "tile": (IM, dict(l=34, h=34, sl=100, sh=100)), "kaleido": (IM, dict(branches=8, x=100)), "croise": (IM, dict(taille=15, contour=4, lum=22, contraste=40)), "feu": (TX, dict(taille=150, avance=1)), "pluie": (IM, dict(taille=34, buee=45, flou=7, quantite=75)), "craie": (IM, dict(taille=4, contour=10, lum=20, contraste=40)), "hatch": (ST, dict(ecart=26, largeur=12)), "edges": (IM, dict(force=180, epais=3)), "cartoon": (IM, dict(niveaux=5, epais=4, seuil=8)), "inner": (SQ, dict(opacite=95, distance=34, lissage=46)),
    "relief": (TX, dict(epais=14, force=130)), "minmax": (IM, dict(rayon=26)), "aqua": (IM, {}), "echo": (EL, dict(n=6, delai=3, decl=72)), "poster": (EL, dict(ips=6)), "turn": (SQ, {}), "shift": (IM, dict(maxi=2)), "texte": (TX, dict(t_fin=60, t_haut=100, t_bas=100, t_y=-150, t_rot=30)), "chemin": (TX, {}),
    "wipe": (IM, dict(fin=48, angle=115, doux=14)), "radial": (IM, dict(fin=38)), "stores": (IM, dict(fin=50, largeur=90, angle=25)), "gwipe": (IM, dict(fin=52, doux=14)), "iris": (IM, dict(rayon=300, x=110, sens=1)), "blocks": (IM, dict(fin=50, largeur=60, hauteur=60)), "cards": (IM, dict(fin=45, cols=8, rangs=4))}
CAS |= {                                                # arrivés avec la 0.8.5
    "mixer": (IM, dict(rr=0, rb=100, bb=0, br=100)), "palette": (IM, {}), "trame": (IM, dict(encres=2, taille=11)), "tramage": (IM, dict(taille=7)), "ascii": (IM, dict(taille=26)), "crt": (IM, dict(ligne=9, force=75)), "vhs": (IM, dict(bave=30, ondule=6, bandes=90, bas=90)),
    "glitch": (IM, dict(quantite=110)), "rvb": (IM, dict(quantite=24)), "ripple": (IM, dict(x=110, y=10, hauteur=24, ecart=90)), "boil": (ST, dict(quantite=14, taille=50)), "etire": (IM, dict(x=60, longueur=260)), "cannele": (IM, dict(largeur=48, force=110)),
    "cells": (IM, dict(look=1, taille=80, bord=6)), "speed": (IM, dict(dedans=190, couleur=(1, 1, 1, 1))), "stars": (IM, dict(ecart=80, taille=11, force=260)), "fluide": (IM, dict(taille=420)), "brule": (IM, dict(fin=42, taille=230), NUIT)}

CAS |= {                                                # arrivés avec la 0.9
    "lueur": (IM, dict(rayon=190, seuil=60, force=150)), "verre": (IM, dict(largeur=330, hauteur=170, rond=85, epais=46, force=130, x=70, y=20)), "objectif": (IM, dict(rayon=34, lames=6)), "progressif": (IM, dict(rayon=60, largeur=70, fondu=140, y=30)), "pellicule": (IM, dict(grain=110, taille=3, vignette=90, poussiere=80, teinte=90)),
    "liquide": ("gouttes", dict(rayon=46, seuil=42)), "neon": (TX, dict(epais=9, rayon=110, couleur=(1, .08, .3, 1), coeur=(1, .85, .9, 1))), "volutes": (IM, dict(taille=330)), "eclaire": (ST, dict(x=-120, y=-110, haut=110, rayon=60, relief=160)), "papier": (ST, dict(marge=26, dechire=80, ombre=70), BLEU), "bord": (TX, dict(rayon=34, force=130, couleur=(1, .75, .4, 1)), BLEU),
    "page": (IM, dict(fin=50, rayon=46)), "encre": (IM, dict(fin=46, portee=520, taille=130, x=60)), "fuites": (IM, dict(force=130, taille=420)), "secousse": (IM, dict(quantite=70, rot=3, flou=130)), "metal": (TX, dict(taille=130)), "huile": (IM, dict(taille=22, relief=90)), "garde": (IM, dict(couleur=(1, .8, .5, 1), tol=30, lum=-15)),
    "holo": (TX, dict(ecart=11, decal=9, brouille=36)), "loupe": (IM, dict(x=120, y=20, rayon=120, zoom=190)), "sphere": (IM, dict(rayon=190)), "froisse": (IM, dict(quantite=140, taille=170)), "trie": (IM, dict(longueur=260, seuil=50, epais=5)), "poussiere": (IM, dict(fin=44, distance=200)), "niveaux": (IM, {}),
    "fractale": (IM, dict(lieu=4, zoom=7)), "newton": (IM, dict(degre=5, zoom=-.6, relief=1)), "lyapunov": (IM, dict(zoom=.1)), "fracgeo": (IM, dict(figure=6, taille=230)), "apollon": (IM, dict(zoom=-.9)), "frac3d": (IM, dict(taille=230)), "bruit": (IM, dict(taille=170, palette=1))}


def seul(o): o.select_set(True); C.view_layer.objects.active = o


def cas(kind):
    base, V, *fond = CAS[kind]
    for o in list(S.objects):
        if o.type != "CAMERA": bpy.data.objects.remove(o)
    from bl_ext.user_default.nemo_kit.comp import set_background
    set_background(S, fond[0] if fond else NUIT); S.frame_set(13)
    if kind == "effector":
        o = pose("ELLIPSE"); taille(o, 44); z = o.scale.x; o.location = (-3.12, 1.56, 0); bpy.ops.nemo_kit.fx_add(kind="repeat"); regle(o, "repeat", dict(n=9, x=78 / z, rangs=5, pas_y=78 / z)); bpy.ops.nemo_kit.fx_add(kind=kind)
        regle(o, kind, dict(rayon=150, bord=100, ech=190, x=0, y=0, couleur=(1, .7, .1, 1))); return
    if kind in {"disp", "couche", "chemin"}:
        b = pose("ELLIPSE" if kind != "disp" else "img")
        if kind == "disp":
            n = b.active_material.node_tree.nodes; q = next(t for t in n if t.type == "TEX_IMAGE"); q.image = bpy.data.images.load(OUT + "/bosses.png")
        else: taille(b, 330 if kind == "chemin" else 420)
        o = pose("img" if kind != "chemin" else "TEXT", nom="autour du cercle "); seul(o); bpy.ops.nemo_kit.fx_add(kind=kind); regle(o, kind, dict(V, **{"c_trace" if kind == "chemin" else "carte": b})); b.location.z -= .5
        if kind == "chemin": taille(o, 560)
        b.hide_render = True
        return
    if CAS[kind][0] == "gouttes":                       # quatre ronds, et l'effet au-dessus d'eux tous
        for x, y, px in ((-1.25, .15, 190), (.1, -.35, 230), (1.35, .3, 170), (.35, 1.05, 130)): o = pose(EL); taille(o, px); o.location = (x, y, 0)
        o = pose("ADJUST"); seul(o); bpy.ops.nemo_kit.fx_add(kind=kind); regle(o, kind, V); return
    if kind in {"spectrum", "scope"}:
        bpy.ops.nemo_kit.place(path=OUT + "/son.wav"); s = C.object; o = pose("RECT"); bpy.ops.nemo_kit.fx_add(kind=kind); regle(o, kind, dict(V, carte=s)); return
    o = pose(base, *((1, 1, 1), "Nemo") if kind == "boite" else ((1, 1, 1), "page") if kind == "souligne" else ((1, 1, 1), "Hello") if kind in {"ecrire", "frappe"} else (CORAIL, "abcde" if kind == "texte" else None))
    if base in {SQ, EL}: taille(o, 350)
    if base == TX: taille(o, 640 if kind == "texte" else 420 if kind == "boite" else 560 if kind in {"souligne", "ecrire", "frappe"} else 480)
    if kind == "trim": bpy.ops.nemo_kit.fx_add(kind="stroke"); regle(o, "stroke", dict(largeur=34, couleur=(1, .23, .12, 1), fond=0))
    if kind == "echo" or kind == "poster":
        taille(o, 190); o.location.x = -3; o.keyframe_insert("location", frame=0); o.location.x = 3; o.location.y = .6; o.keyframe_insert("location", frame=22); S.frame_set(17)
    if kind == "boole":
        o.location.x = -.8; b = pose(EL, JAUNE); taille(b, 270); b.location = (1.1, -.8, 0); V = dict(V, avec=b); bpy.ops.object.select_all(action="DESELECT"); seul(o)
    seul(o)
    if kind == "vertical": o.data.body, o.data.size, o.data.align_x, o.scale = "NEMO\nKIT", 1.05, "CENTER", (1, 1, 1); o.location.x = .65
    if kind == "texte": S.frame_set(0); bpy.ops.nemo_kit.animate_text(style="WAVE", by="0", out="IN"); S.frame_set(9); return
    print("POSE", kind, bpy.ops.nemo_kit.fx_add(kind=kind)); x = C.object; i = regle(x, kind, V)
    if kind == "curves": curves.shape(x, i, [(0, 0), (.3, .12), (.65, .85), (1, 1)], 0)
    if kind == "maille": fx.set_param(x, i, fx.FX[kind][3][2], tuple(v for k in range(16) for v in ((90 * math.sin(k * 2.1), 80 * math.cos(k * 1.7)) if 0 < k % 4 < 3 else (0, 0))))
    if kind == "feu":
        from bl_ext.user_default.nemo_kit import fx_feu_pose; S.frame_set(9); fx_feu_pose.calcule(x, i)
    if kind == "grains":
        from bl_ext.user_default.nemo_kit import fx_grains_ui; fx_grains_ui.model(x, i, "Confettis", S); regle(x, kind, dict(depart=-.4, taille=30, elan=700))
    if kind == "rope":
        from bl_ext.user_default.nemo_kit import fx_rope_suivi; fx_rope_suivi.settle(S, True)


for k in fx.FX:
    if k in {"turn", "shift", "follow"}: continue        # rien à montrer sur une image fixe
    if k not in CAS or SEUL != [""] and k not in SEUL: continue
    try:
        cas(k); C.view_layer.update(); r.filepath = f"{OUT}/{k}.png"; bpy.ops.render.render(write_still=True)
    except Exception as e: print("RATE", k, type(e).__name__, str(e)[:160])
print("MANQUE", [k for k in fx.FX if k not in CAS])
