"""Convertir le son en clés, comme « Convertir l'audio en images clés » : un nul « Amplitude audio » dont les curseurs suivent le son.
En plus des canaux d'After : graves, médiums et aigus séparés, pour qu'une forme réagisse à la grosse caisse et une autre à la cymbale."""
import os
import bpy
from bpy.props import BoolProperty, FloatProperty
from . import fx, fx_pile, son_fondu, sound
from .langue import ailleurs
from .reperes import T, in_comp

NAME, SLIDERS = "Amplitude audio", ("Canal gauche", "Canal droit", "Deux canaux", "Graves", "Médiums", "Aigus")
BANDS = ((20, 160), (160, 2500), (2500, 16000))


def levels(path, times, step):
    """Pour chaque instant : gauche, droite, les deux, puis graves, médiums, aigus, de 0 à 100"""
    import aud
    import numpy as np
    snd = aud.Sound(path)
    d, rate = np.asarray(snd.data(), np.float32), snd.specs[0]
    d = d.reshape(len(d), -1)
    ch = (d[:, 0], d[:, min(1, d.shape[1] - 1)])
    mono = d.mean(1)
    n, w = max(1, int(rate * step)), 2048
    win, freq = np.hanning(w), np.fft.rfftfreq(w, 1 / rate)
    out = np.zeros((len(times), 6))
    for k, t in enumerate(times):
        a = int(t * rate)
        if t < 0 or a >= len(mono):
            continue
        for c in (0, 1):
            out[k, c] = np.sqrt(np.mean(ch[c][a:a + n] ** 2))
        out[k, 2] = (out[k, 0] + out[k, 1]) / 2
        z = max(0, a + n // 2 - w // 2)
        q = mono[z:z + w]
        f = np.abs(np.fft.rfft(np.pad(q, (0, w - len(q))) * win)) ** 2
        for b, (lo, hi) in enumerate(BANDS):
            out[k, 3 + b] = np.sqrt(f[(freq >= lo) & (freq < hi)].sum() * 2 / (win ** 2).sum() / w)
    return out * 100


def smooth(v, fall):
    """Monte d'un coup, redescend doucement : le geste d'un vumètre"""
    if fall > 0:
        k = fall / (1 + fall)
        for i in range(1, len(v)):
            v[i] = v[i].clip(v[i - 1] * k)
    return v


def convert(context, L, fall, stretch):
    import numpy as np
    from .courbes import dense
    t, s = T(), context.scene
    fps, F = s.render.fps / s.render.fps_base, np.arange(s.frame_start, s.frame_end + 1)
    total = np.zeros((len(F), 6))
    for o in L:
        db = T().curves_for(o, sound.PATH)
        gain = np.array([10 ** ((db[0].evaluate(f) if db else o.get("ak_db", 0.0)) / 20) for f in F])
        q = sound.fondus(o, s)
        gain *= [son_fondu.gain(q, f) for f in F]
        a, b = t.span_of(o, s)
        on = (F >= a) & (F <= b)
        total += levels(bpy.path.abspath(o["ak_son"]), (F - o.get("ak_start", 0.0)) / fps, 1 / fps) * (gain * on)[:, None]
    total = smooth(total, fall)
    if stretch:                                         # chaque curseur va jusqu'à 100 : plus facile à brancher
        total = total / np.maximum(total.max(0), 1e-6) * 100
    keep = [o.name for o in t.picked_layers(context)]
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="NULL")
    n = context.object
    n.name = NAME
    for k, name in enumerate(SLIDERS):
        i = fx.add(context, n, "slider")
        fx_pile.rename(n, i, name)
        dense(n, fx_pile.path(i, "curseur"), None, F, total[:, k])
    n.update_tag()
    return n, keep


class AK_OT_sound_keys(bpy.types.Operator):
    "Crée un nul « Amplitude audio » dont les curseurs suivent le son : volume, graves, médiums, aigus"
    bl_idname = "nemo_kit.sound_keys"
    bl_label = "Convertir l'audio en images clés"
    bl_options = {"REGISTER", "UNDO"}
    fall: FloatProperty(name="Retombée (images)", default=3, min=0, max=100, description="Adoucit la descente après chaque coup ; 0 suit le son tel quel")
    stretch: BoolProperty(name="Aller jusqu'à 100", default=True, description="Chaque curseur va de 0 à 100 ; sinon l'amplitude réelle")

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        every = [o for o in context.scene.objects if o.get("ak_son") and os.path.exists(bpy.path.abspath(o["ak_son"]))]
        L = [o for o in every if o.select_get()] or [o for o in every if o.ak_visible]
        if not L:
            self.report({"INFO"}, "Aucun calque avec du son dans cette compo")
            return {"CANCELLED"}
        n, _keep = convert(context, L, self.fall, self.stretch)
        self.report({"INFO"}, f"« {n.name} » suit le son. Relier une propriété à un de ses curseurs, avec la spirale")
        return {"FINISHED"}


class AK_OT_sound_react(bpy.types.Operator):
    "Les calques sélectionnés grossissent avec le son"
    bl_idname = "nemo_kit.sound_react"
    bl_label = "Réagir au son"
    bl_options = {"REGISTER", "UNDO"}
    band: bpy.props.EnumProperty(name="Écouter", items=[(n, n, "") for n in ("Graves", "Médiums", "Aigus", "Deux canaux")])
    amount: FloatProperty(name="Ampleur (%)", default=25, min=-90, max=500)

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        from . import expr_commandes
        s, names = context.scene, (NAME, *ailleurs(NAME))    # le nul d'un projet fait dans une autre langue sert aussi
        L = [o for o in T().picked_layers(context) if not o.get("ak_son") and not o.name.startswith(names)]
        if not L:
            self.report({"INFO"}, "Sélectionner les calques qui doivent réagir")
            return {"CANCELLED"}
        n = next((o for o in s.objects if o.name.startswith(names)), None)
        if n is None:
            bpy.ops.nemo_kit.sound_keys()
            n = next((o for o in s.objects if o.name.startswith(names)), None)
            if n is None:
                self.report({"INFO"}, "Importer d'abord un son dans la compo")
                return {"CANCELLED"}
        have = {fx_pile.title(n, i, k) for i, k, _on in fx_pile.stack(n)}
        band = next((b for b in (self.band, *ailleurs(self.band)) if b in have), self.band)
        for o in L:
            expr_commandes.put(o, "scale", f's = 1 + thisComp.layer("{n.name}").effect("{band}")("Curseur")/100*{self.amount / 100:g};\nvalue.length > 2 ? [value[0]*s, value[1]*s, value[2]] : [value[0]*s, value[1]*s]')
        T().pick(context, L)
        return {"FINISHED"}


classes = (AK_OT_sound_keys, AK_OT_sound_react)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
