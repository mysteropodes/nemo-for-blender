"""Ce que garde ou refait une scène 3D : blender -b 3d.blend --python essai_3d.py -- <bibliothèque>. Le projet vient de banc_3d.py ; une largeur de 640 suffit."""
import os
import sys
import numpy as np
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lit_compo
import moteur
import tranches_3d

bon = []


def ok(nom, vrai, dit=""):
    bon.append(bool(vrai))
    print(f"BANC {'ok' if vrai else 'ECHEC'} {nom} {dit}", flush=True)


def prend(c, T, m, f):
    c.scene.frame_set(f)
    return m.image(T.image(m, c.image(), c.hauteurs)).copy(), T.temps["passages"]


s = bpy.data.scenes["9_3d_fixe"]
avant = [len(getattr(bpy.data, n)) for n in ("scenes", "objects", "cameras", "worlds", "collections")]
c = lit_compo.ouvre(s)
T = tranches_3d.Tranches(c, 2)
with moteur.Moteur(sys.argv[-1], c.largeur, c.hauteur) as m:
    m.fond(*c.fond)
    c.envoie(m)
    a, n = prend(c, T, m, 1)
    ok("deux passages : derrière et devant", n == 2, n)
    b, n = prend(c, T, m, 40)
    ok("scène immobile : rien à refaire, les calques bougent", n == 0 and (a != b).any(), n)
    o = next(q for q in s["ak_decor"].objects if q.name.startswith("Poteau"))
    o.location.x += .8
    d, n = prend(c, T, m, 41)
    ok("un objet déplacé à la main se voit", n == 2 and (np.abs(d.astype(int) - b)[..., :3].max(2) > 60).mean() > .02, n)
    o.location.x -= .8
    b, n = prend(c, T, m, 42)
    q, z = c.image().copy(), np.arange(len(c.hauteurs)) * .15       # des calques étagés dans la scène
    U = tranches_3d.Tranches(c, 2, serres=0)             # une image entre tous les calques, comme le kit
    for nom, x, y in (("en haut à gauche, rien ne passe devant eux", .02, .02), ("l'un derrière le poteau", .4, .3), ("sur le sol", .1, .75)):
        q["matrice"][:, 4:] = [((x + .03 * i) * c.largeur, (y + .04 * i) * c.hauteur) for i in range(len(q))]
        q["matrice"][:, :4] *= .5 if nom.startswith("en haut") else 1
        d = m.image(T.image(m, q, z)).copy()
        n = T.temps["passages"]
        U.faites.clear()
        T.faites.clear()
        e = np.abs(m.image(U.image(m, q, z)).astype(int) - d)[..., :3].max(2)
        ok(f"moins d'images 3D, le même résultat : {nom}", n < U.temps["passages"] and (e > 24).mean() < .004, (n, U.temps["passages"], round(float((e > 24).mean()), 5)))
    U.ferme()
    b, n = prend(c, T, m, 42)
    k = c.decor                                         # sa fin dans la timeline : le kit la pose avec des clés
    for f, v in ((42, False), (43, True)):
        k.hide_render = k.hide_viewport = v
        for q in ("hide_render", "hide_viewport"):
            k.keyframe_insert(q, frame=f)
    prend(c, T, m, 42)
    d, n = prend(c, T, m, 43)
    fond = d[:4, :, :3].astype(int)
    ok("après sa fin : le fond de la compo seul", fond.max() - fond.min() <= 1 and fond.max() < 45, (n, d[0, 0].tolist()))
    d, n = prend(c, T, m, 42)
    ok("remontrée, elle revient comme avant", np.abs(d.astype(int) - b).max() <= 2, int(np.abs(d.astype(int) - b).max()))
T.ferme()
c.ferme()
ok("rien ne reste dans le projet", avant == [len(getattr(bpy.data, n)) for n in ("scenes", "objects", "cameras", "worlds", "collections")])
print("RESULTAT", "ok" if all(bon) else "ECHEC", flush=True)
sys.exit(not all(bon))
