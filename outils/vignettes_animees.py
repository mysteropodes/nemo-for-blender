"""Les vignettes animées de la liste d'effets : douze images par effet, l'effet qui arrive (puis repart) ou qui tourne en boucle.
Dans Blender : AK_VIGN=<dossier> [AK_SEUL=blur,glow] Blender -b --python outils/vignettes_animees.py ; puis python3 outils/planche_effets.py <dossier> anime"""
import os
RIEN = os.environ.get("AK_SEUL", ""); os.environ["AK_SEUL"] = "personne"        # seulement ses outils : il ne rend rien
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vignettes_effets.py"), encoding="utf-8").read(), "vignettes_effets.py", "exec"))
SEUL = RIEN.split(",") if RIEN else []
N = 12
Z = lambda *k: {q: 0 for q in k}
# effet → départ des réglages ; ils vont de là à leur valeur dans CAS, puis reviennent
VA = {"boite": dict(ouvre=0), "souligne": dict(fin=0), "ecrire": dict(fin=0), "cloneur": dict(venue=0), "camembert": dict(ouvre=0), "angles": Z("hg", "hd", "bd", "bg"), "vertical": dict(v_ecart=0, v_colonne=0), "blur": Z("rayon"), "dblur": Z("rayon"), "rblur": Z("zoom"), "sharp": Z("total"), "bright": Z("lum", "con"), "tint": Z("total"), "levels": dict(ib=0, iw=255), "curves": Z("total"), "expo": dict(expo=-1.3), "tri": dict(melange=100), "bw": dict(r=-60, j=-20),
      "vib": dict(vib=-100, sat=-40), "swap": Z("tol", "doux"), "lut": Z("total"), "photo": Z("densite"), "balance": dict(sb=-80, mr=50, mb=-50, cr=-60), "grain": Z("quantite"), "invert": Z("total"), "mask": Z("doux"), "luma": dict(noir=10), "sansnoir": Z("total"), "choke": dict(quantite=20),
      "couche": Z("opacite"), "twirl": dict(angle=-190), "bulge": Z("hauteur"), "aberration": Z("quantite"), "pin": Z("hgx", "hgy", "bgx", "bgy", "hdx", "hdy", "bdx"), "disp": Z("x", "y"), "transfo": dict(sx=100, sy=100, rot=0, skew=0), "warp": dict(force=-60),
      "mirror": dict(y=-110), "bend": dict(force=-70), "polar": Z("part"), "lens": Z("force"), "bezier": Z("h1y", "h2y", "b1y", "b2y", "g1x", "d2x"), "trim": dict(debut=0, fin=2), "corner": Z("rayon"), "offset": dict(quantite=-16), "pucker": dict(quantite=-45),
      "zigzag": Z("taille"), "forme": dict(creux=0, rot=-72), "stroke": Z("largeur"), "fill": Z("opacite"), "quatre": Z("opacite"), "grille": dict(largeur=150, hauteur=150), "damier": dict(largeur=170, hauteur=170), "repeat": dict(x=0, rot=0), "effector": dict(x=-330),
      "rramp": dict(rayon=30), "sweep": dict(x=-260), "flare": dict(x=-330, y=-130), "rays": Z("longueur"), "degrade": dict(fx=-120, fy=170), "key": Z("tol", "doux"), "shadow": Z("distance", "lissage"), "extrude": Z("profondeur"), "glow": Z("force"), "vignette": Z("quantite"),
      "mosaic": dict(h=110, v=62), "seuil": dict(niveau=70), "postcol": dict(niveaux=14), "tile": dict(l=100, h=100), "croise": dict(epais=0, contour=0), "craie": dict(lum=100, contour=0), "hatch": Z("fin"), "edges": Z("force"), "cartoon": Z("trait"), "inner": Z("distance", "lissage"), "minmax": Z("rayon"), "tube": dict(tour=0),
      "wipe": Z("fin"), "radial": Z("fin"), "stores": Z("fin"), "gwipe": Z("fin"), "iris": Z("rayon"), "blocks": Z("fin"), "cards": Z("fin"), "chemin": dict(c_debut=0)}
VA |= {"mixer": dict(rr=100, rb=0, bb=100, br=0), "trame": dict(taille=3), "tramage": dict(taille=1), "ascii": dict(taille=9), "rvb": Z("quantite"), "etire": Z("longueur"), "cannele": Z("force", "relief"), "brule": Z("fin")}
VA |= {"lueur": Z("force"), "verre": dict(x=-260), "objectif": Z("rayon"), "progressif": Z("rayon"), "liquide": dict(seuil=88), "neon": Z("force"), "eclaire": dict(x=170), "papier": Z("marge", "distance"), "bord": Z("force"), "page": Z("fin"), "encre": Z("fin"), "metal": dict(melange=100), "huile": dict(taille=3), "garde": Z("total"),
       "loupe": dict(x=-240), "froisse": Z("quantite"), "trie": Z("longueur"), "poussiere": Z("fin"), "fractale": dict(zoom=-1), "fracgeo": Z("etapes")}
JUSQUE = {"page": 100, "encre": 100, "poussiere": 100, "ecrire": 100, "brule": 100, "wipe": 100, "radial": 100, "stores": 100, "gwipe": 100, "blocks": 100, "cards": 100}                 # une transition va au bout
# effet → réglage qui fait un tour complet : la boucle se referme
TOUR = {"newton": ("evolution", 360), "lyapunov": ("evolution", 360), "apollon": ("coupe", 360), "frac3d": ("tourne", 360), "sphere": ("evolution", 360), "hue": ("teinte", 360), "ramp": ("angle", 360), "wave": ("phase", 360), "kaleido": ("rot", 90), "relief": ("direction", 360), "palette": ("phase", 360), "cells": ("evolution", 360), "stars": ("evolution", 360), "fluide": ("evolution", 360), "ripple": ("evolution", 360)}
# effets qui vivent avec le temps : première image, pas
TEMPS = {"frappe": (0, 2.3), "pellicule": (5, 2), "volutes": (5, 6), "fuites": (5, 6), "secousse": (5, 2), "holo": (5, 1), "niveaux": (5, 5), "feu": (5, 2), "pluie": (5, 2), "crt": (5, 1), "vhs": (5, 1), "glitch": (5, 1), "boil": (5, 1), "speed": (5, 1), "grains": (6, 2.4), "particles": (30, 1), "shatter": (1, 2), "haze": (5, 1), "caustic": (5, 1), "ondes": (5, 1), "reseau": (5, 2), "spectrum": (4, 1), "scope": (4, 1), "echo": (6, 1.5), "poster": (2, 2), "rope": (2, 2), "texte": (0, 2)}
EVOLUE = {"fractal": 25, "turb": 14, "bolt": 60, "rough": 30, "aqua": 20, "bruit": 25}      # évolution par image


def reglages(o, kind, f):
    """Les réglages de cet instant, f de 0 à 1"""
    V, W = {q[0]: q for q in fx.FX[kind][3]}, CAS[kind][1]
    ease = f * f * (3 - 2 * f)
    if kind in VA:
        return {k: a + ((JUSQUE[kind] if kind in JUSQUE and k == "fin" else W.get(k, V[k][3])) - a) * ease for k, a in VA[kind].items()}
    if kind in TOUR:
        k, d = TOUR[kind]
        return {k: W.get(k, V[k][3]) + d * f}
    return {"evolution": EVOLUE[kind] * f * N} if kind in EVOLUE else {}


r.resolution_percentage, S.eevee.taa_render_samples = 50, 12
for k in fx.FX:
    if k not in CAS or SEUL and k not in SEUL or not (k in VA or k in TOUR or k in TEMPS or k in EVOLUE or k in {"boole", "maille"}) or all(os.path.exists(f"{OUT}/anime/{k}_{n:02}.png") for n in range(N)) and not SEUL: continue
    try:
        cas(k); o = next(x for x in S.objects if x.type != "CAMERA" and any(q[1] == k for q in fx_pile.stack(x)))
        rest = [b for b in S.objects if b.type != "CAMERA" and b != o]; at = [b.location.copy() for b in rest]; P = o.get(fx_pile.prop(next(n for n, q, _on in fx_pile.stack(o) if q == k), "points")) if k == "maille" else None
        for n in range(N):
            f = n / N if k in TOUR else n / (N - 1)
            if k in TEMPS: S.frame_set(int(TEMPS[k][0] + TEMPS[k][1] * n))
            V = reglages(o, k, f)
            if V: regle(o, k, V)
            if k == "boole": rest[0].location.x = at[0].x + (1 - f) * 1.8
            if k == "maille": i = next(n_ for n_, q, _on in fx_pile.stack(o) if q == k); fx.set_param(o, i, fx.FX[k][3][2], tuple(v * f for v in P))
            C.view_layer.update(); r.filepath = f"{OUT}/anime/{k}_{n:02}.png"; bpy.ops.render.render(write_still=True)
    except Exception as e: print("RATE", k, type(e).__name__, str(e)[:160])
