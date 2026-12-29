"""Les lettres que le moteur bouge lui-même : blender -b kit_11.blend --python essai_lettres.py -- <bibliothèque>
Chaque réglage d'un texte animé doit donner la même image que les lettres calculées par Blender, dans un sens comme dans l'autre ; le projet doit revenir comme il était."""
import importlib
import json
import os
import sys
import time
import numpy as np
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import du_kit  # noqa: F401 — avant les modules du moteur
import lit_compo
import lit_instants
import lit_lettres
import moteur

KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
fx, fx_pile, noms_texte = (importlib.import_module(f"{KIT}.{n}") for n in ("fx", "fx_pile", "noms_texte"))
PROPS = importlib.import_module(f"{KIT}.text_range").PROPS
IMAGES = (1, 60, 25, 100, 40)
bon = []


def ok(nom, vrai, dit=""):
    bon.append(bool(vrai))
    print(f"BANC {'ok' if vrai else 'ECHEC'} {nom} {dit}", flush=True)


def regle(o, *animateurs):
    """Remplace les animateurs du texte : à chacun ses propriétés, et le reste (by, shape, rand…)"""
    for i, _k, _on in list(fx_pile.stack(o)):
        fx.drop(o, i)
    fx.save(o, [])
    for A in animateurs:
        i = fx.add(bpy.context, o, "texte")
        o[f"fx{i}_use"] = json.dumps([k for k in A if k in PROPS])
        for k, v in A.items():
            nom = f"fx{i}_{k}"
            if isinstance(v, tuple) and k != "t_couleur":           # deux valeurs : du début à la fin
                for f, x in zip((1, 90), v):
                    o[nom] = type(o[nom])(x)
                    o.keyframe_insert(f'["{nom}"]', frame=f)
            else:
                o[nom] = v
    fx.rebuild(o)


def images(s, prend):
    vraie = lit_lettres.prends
    if not prend:
        lit_lettres.prends = lambda _objets: {}
    try:
        s.frame_set(IMAGES[0])
        c = lit_compo.ouvre(s)
        m = moteur.Moteur(sys.argv[-1], c.largeur, c.hauteur)
        m.fond(*c.fond)
        with c, m:
            t = time.perf_counter()
            vues = [lit_instants.dessine(c, m, f).astype(int) for f in IMAGES]
            return vues, len(c._textes), (time.perf_counter() - t) / len(IMAGES) * 1e3
    finally:
        lit_lettres.prends = vraie


def etat(T):
    bpy.context.view_layer.update()
    return [(o.name, o.data.name, o.data.body, [(m.name, m.show_viewport) for m in o.modifiers], [str(getattr(v, "value", v)) for m in o.modifiers for v in lit_lettres._entrees(m).values()]) for o in T], len(bpy.data.curves)


COULEUR = (1.0, .2, .05, 1.0)
CAS = {
    "formes et échelle": [[dict(shape=n % 6, t_ech=20.0, t_decalage=(-100, 100))] for n in range(12)],
    "mots et lignes, rotation": [[dict(by=n % 3, shape=n % 6, t_rot=70.0, t_ech=160.0, t_decalage=(-100, 100), t_haut=80.0 if n % 2 else 0.0, t_bas=-60.0 if n % 5 == 0 else 0.0)] for n in range(12)],
    "approche, couleur, opacité": [[dict(shape=n % 6, by=n % 2, t_approche=float(40 - n * 10), t_couleur=COULEUR, t_opacite=30.0, t_debut=(0, 100))] for n in range(12)],
    "ordre au hasard": [[dict(by=n % 3, rand=1, seed=n * 7 + 1, t_y=50.0, t_x=-30.0, t_opacite=0.0, t_decalage=(0, 100))] for n in range(12)],
    "plusieurs animateurs": [[dict(t_y=40.0, t_rot=30.0, t_debut=(0, 100)), dict(by=1, shape=3, t_ech=180.0, t_approche=20.0, t_decalage=(-100, 100)), dict(by=2, t_couleur=COULEUR, t_opacite=60.0, t_quantite=(-100, 100))][:2 + n % 2] for n in range(12)],
}
s = next(s for s in bpy.data.scenes if s.name.startswith("3_"))
bpy.context.window_manager.windows[0].scene = s
s.render.resolution_x, s.render.resolution_y = s.render.resolution_x // 2 * 2, s.render.resolution_y // 2 * 2
T = [o for o in s.objects if o.type == "FONT"]
CORPS = "Les lettres arrivent", "Deux lignes ici\net là, plus courte", "Été : à l'œil, ç%8@ &", "  un  espace\n\n trois lignes"
for n, o in enumerate(T):
    o.data.body, o.data.align_x = CORPS[n % 4], ("LEFT", "CENTER", "RIGHT")[n % 3]
    noms_texte.follow(o)                                # le nom d'un calque suit son texte : que ce soit fait avant la comparaison
for nom, L in CAS.items():
    for o, A in zip(T, L):
        regle(o, *A)
    s.frame_set(1)
    avant = etat(T)
    (a, n, ta), (b, zero, tb) = images(s, True), images(s, False)
    e = [int(np.abs(x - y).max()) for x, y in zip(a, b)]
    combien = [int((np.abs(x - y).max(2) > 1).sum()) for x, y in zip(a, b)]
    ok(nom, n == len(T) and zero == 0 and max(combien) == 0, f"{n} textes sur {len(T)}, écart {e}, pixels {combien}, {ta:.0f} ms au lieu de {tb:.0f}")
    ok(f"{nom} : ils bougent", max(np.abs(a[0] - x).max() for x in a[1:]) > 60)
    s.frame_set(1)
    ok(f"{nom} : le projet est rendu comme il était", etat(T) == avant, [q for q in zip(etat(T)[0], avant[0]) if q[0] != q[1]][:1])
regle(T[0], dict(sel=1, t_y=30.0))
c = lit_compo.ouvre(s)
ok("un texte qui tremble reste à Blender", T[0] not in c._textes and len(c._textes) == len(T) - 1)
c.ferme()
print("RESULTAT", "ok" if all(bon) else "ECHEC", flush=True)
sys.exit(not all(bon))
