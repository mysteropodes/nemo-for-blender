"""L'aperçu en mémoire : le son de la zone lue, monté d'après les bandes de la compo et leurs niveaux, puis rejoué en boucle. C'est lui qui donne l'heure à l'image."""
import os
import time
import bpy
import numpy as np
from . import son_fondu
from .sound import LOW, PATH
from .units import T

FORT = [1.0]                                            # les essais se font sans bruit


def _niveau(x, scene, a, b):
    """Le volume de la bande à chaque image : le niveau du calque, en décibels, ou le réglage de la bande"""
    o = next((o for o in scene.objects if o.get("ak_sid") == x.name), None)
    if o is None:
        fc = next((c for c in T().curves_of(scene) if c.data_path.endswith(f'["{x.name}"].volume')), None)
        return [fc.evaluate(f) for f in range(a, b + 1)] if fc else [x.volume]
    fc = next((c for c in T().curves_of(o) if c.data_path == PATH and not c.mute), None)
    D = [fc.evaluate(f) for f in range(a, b + 1)] if fc else [o.get("ak_db", 0.0)]
    return [10 ** (d / 20) if d > LOW + .05 else 0.0 for d in D]


def _ouvre(son):
    """Le son lui-même : celui que Blender a déjà ouvert (il peut être rangé dans le projet), sinon son fichier"""
    import aud
    f = son.evaluated_get(bpy.context.evaluated_depsgraph_get()).factory or son.factory
    p = bpy.path.abspath(son.filepath, library=son.library)
    return f or (aud.Sound(p) if os.path.isfile(p) else None)


def monte(scene, a, b):
    """Le son des images a à b, ou None s'il n'y en a pas"""
    import aud
    se = scene.sequence_editor
    if se is None or not scene.use_audio:
        return None
    fps = scene.render.fps / scene.render.fps_base
    piste, n = aud.Sequence(channels=2, rate=48000, fps=fps, muted=False), 0
    for x in se.strips_all:
        d, g = max(a, x.left_handle), min(b + 1, x.right_handle)
        if x.type != "SOUND" or x.mute or x.sound is None or g <= d:
            continue
        son = _ouvre(x.sound)
        if son is None:
            continue
        saute = (d - x.content_start) / fps + getattr(x, "sound_offset", 0.0)
        e, n = piste.add(son, (d - a) / fps, (g - a) / fps, max(0.0, saute)), n + 1
        V = son_fondu.suivi(x, _niveau(x, scene, a, b), a, b)
        for i, v in enumerate(V):
            e.setAnimationData(aud.AP_VOLUME, i, [v * scene.audio_volume], len(V) > 1)
    if not n:
        return None
    k = round((b + 1 - a) / fps * piste.specs[0])       # mélangé d'avance : une piste vivante ferait tomber Blender s'il se ferme pendant qu'elle joue
    d = np.zeros((k, 2), np.float32)
    m = np.asarray(piste.limit(0, (b + 1 - a) / fps).data(), np.float32)[:k]
    d[:len(m)] = m
    return aud.Sound.buffer(d, piste.specs[0])


class Horloge:
    """L'heure de la lecture, en images depuis le début de la zone. Avec du son, c'est celle du son"""

    def __init__(self, scene, a, b, depart):
        import aud
        self.fps, self.n, self.main = scene.render.fps / scene.render.fps_base, b + 1 - a, None
        self.t0 = time.perf_counter() - depart / self.fps
        try:
            piste = monte(scene, a, b)
            if piste is not None:
                self.main = aud.Device().play(piste)
                self.main.volume, self.main.loop_count, self.main.position = FORT[0], -1, depart / self.fps
        except Exception as e:                          # pas de sortie son, fichier disparu : l'image se lit quand même
            print("Nemo Kit, son de l'aperçu :", e)
            self.main = None

    def image(self):
        """0 est la première image de la zone ; à la fin, elle repart au début"""
        t, tour = time.perf_counter() - self.t0, self.n / self.fps
        if self.main is not None:
            try:                                        # le son avance par paquets : il règle notre horloge sans la faire sauter
                e = (self.main.position - t + tour / 2) % tour - tour / 2 if self.main.status else None
            except Exception:
                e = None
            if e is None:                               # le son s'est arrêté (sortie débranchée) : l'horloge du Mac continue seule
                self.main = None
            else:
                e *= 1 if abs(e) > .08 else .05
                self.t0, t = self.t0 - e, t + e
        return int(t * self.fps + 1e-3) % self.n

    def stop(self):
        if self.main is not None:
            try:
                self.main.stop()
            except Exception:
                pass
            self.main = None
