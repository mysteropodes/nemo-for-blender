"""Le son d'un calque dont le temps est modifié : rejoué à cette vitesse dans un nouveau son, rangé dans le projet. Le rendu et la lecture le lisent sans Nemo Kit.
Seuls les calques à qui on l'a demandé (« ak_voix ») passent par ici ; les autres se taisent quand leur vitesse change, comme avant."""
import hashlib
import os
import uuid
import bpy
from . import temps_video as tv
from .reperes import T

SUIT, SIGNE = "ak_voix", "ak_signe"                     # 1 : garde la hauteur ; 2 : comme une bande. Sur la bande de montage : ce dont elle a été tirée
RATE = 48000
_refus = set()                                          # ce qui n'a pas pu se faire : on ne recommence pas à chaque passage


def suit(o):
    return int(o.get(SUIT, 0))


def instants(o, scene, a, b):
    """L'endroit lu dans le fichier son, en secondes, au début de chaque image de a à b, et à la fin de la dernière"""
    propre = o.get("ak_fps", 1) / (o.get(tv.DU_FICHIER) or o.get("ak_fps", 1))       # cadence changée : le son du fichier va d'autant plus vite
    fc = next(iter(T().curves_for(o, tv.PATH)), None) if "ak_remap" in o and T() else None
    L = [fc.evaluate(f) if fc else tv.now(o, scene, f) for f in range(a, b + 2)]
    tour = o["ak_n"] / o["ak_fps"] if "ak_n" in o and o.get(tv.TOURS, 1) > 1 else 0
    return [(v % tour if tour else v) * propre for v in L]


def signe(o, L):
    """Ce son-là, à ce parcours-là. Même signature : rien à refaire"""
    return hashlib.md5(repr((o["ak_son"], suit(o), [round(v, 4) for v in L])).encode()).hexdigest()


def _echantillons(L, par):
    """Le parcours, échantillon par échantillon. par : échantillons par image. Un saut (boucle) reste un saut"""
    import numpy as np
    L = np.asarray(L, np.float64)
    x = np.arange(int(round((len(L) - 1) * par))) / par
    i = np.minimum(x.astype(int), len(L) - 2)
    k, d = x - i, np.diff(L)
    if len(d) > 1:
        saut = d < -.5 * max(L.max(), 1e-6)             # la boucle repart du début : on finit à la vitesse d'avant
        d = np.where(saut, np.roll(d, 1), d)
    return L[i] + d[i] * k


def ecrit(o, L, fps):
    """Rejoue le son du calque sur ce parcours → le fichier, dans le dossier temporaire"""
    import aud
    import numpy as np
    from . import son_vitesse
    lu = _echantillons(L, RATE / fps)
    lo, hi = max(0.0, float(lu.min()) - .2), float(lu.max()) + .2
    s = aud.Sound(bpy.path.abspath(o["ak_son"])).resample(RATE, 1).limit(lo, hi)
    d = np.asarray(s.data(), np.float32)
    d = d.reshape(-1, 1) if d.ndim == 1 else d
    d = d[:, :2]                                        # une seule voie reste une seule voie : Blender la joue moins fort au milieu
    out = son_vitesse.rejoue(d, (lu - lo) * RATE, RATE, suit(o) == 1)
    p = os.path.join(bpy.app.tempdir, f"ralenti_{uuid.uuid4().hex[:10]}.flac")
    aud.Sound.buffer(np.ascontiguousarray(np.clip(out, -1, 1)), RATE).write(p, RATE, d.shape[1], aud.FORMAT_S16, aud.CONTAINER_FLAC, aud.CODEC_FLAC)
    return p


def bande(scene, se, x, sid, o, a, b, oublie):
    """La bande de ce calque, tenue d'accord avec son temps. x : celle d'avant, ou None ; oublie : comment la retirer → la bande, ou None si le son ne se lit pas"""
    L = instants(o, scene, a, b)
    s = signe(o, L)
    if x is not None and x.get(SIGNE) == s:
        return x
    if s in _refus:
        return None
    try:
        p = ecrit(o, L, scene.render.fps / scene.render.fps_base)
        if x is not None:
            oublie(scene, se, x)
        used = {q.channel for q in se.strips_all}
        x = se.strips.new_sound(sid, p, next(c for c in range(1, 129) if c not in used), a)
        x.sound.pack()
        x.sound[tv.FABRIQUE] = True
        x.sound.name = os.path.splitext(os.path.basename(o["ak_son"]))[0] + " (ralenti)"
        x.name, x["ak_de"], x[SIGNE] = sid, o["ak_son"], s
        os.remove(p)
        return x
    except Exception as e:                              # fichier disparu ou illisible : le calque se tait, le reste continue
        print("Nemo Kit, son ralenti :", e)
        _refus.add(s)
        return None
