"""Le son est un calque : une barre avec sa forme d'onde, un niveau en décibels qui s'anime, l'œil pour couper.
Le calque est un nul invisible, ou la vidéo elle-même. Chacun a sa bande dans le montage de Blender, tenue à jour ici."""
import os
import uuid
import bpy
from . import son_fondu, son_ralenti
from .reperes import T, in_comp

PATH, LOW, HIGH = '["ak_db"]', -96.0, 24.0
VOLUME = f"pow(10,d/20) if d>{LOW + .05} else 0"
RATE = 200                                              # crêtes par seconde
_peaks, _todo = {}, []


def pure(o):
    return bool(o and o.type == "EMPTY" and o.get("ak_son"))


def readable(path):
    """Ce fichier contient-il du son ?"""
    import aud
    try:
        return aud.Sound(path).specs[1] > 0
    except Exception:
        return False


def level(o):
    if "ak_db" not in o:
        o["ak_db"] = 0.0
        o.id_properties_ui("ak_db").update(min=LOW, max=HIGH, soft_min=-48.0, soft_max=12.0, description="Niveau du son, en décibels")


def give(o, path, start):
    """Donne ce son au calque"""
    o["ak_son"], o["ak_sid"] = path, "ak_" + uuid.uuid4().hex[:12]
    if "ak_start" not in o:
        o["ak_start"] = float(start)
    level(o)


def new(context, path):
    from . import empile
    s = context.scene
    o = bpy.data.objects.new(os.path.splitext(os.path.basename(path))[0], None)
    o.empty_display_type, o.empty_display_size = "PLAIN_AXES", .0001
    give(o, path, s.frame_current)
    empile.add_layer(context, o)
    settle(s)
    if T() and s.sequence_editor:
        x = s.sequence_editor.strips_all.get(o["ak_sid"])
        if x:
            T().give_span(o, s)
            T().set_span(o, s.frame_current, s.frame_current + max(1, round(x.content_duration)) - 1)
            settle(s)
    s.sync_mode = "FRAME_DROP"                          # la lecture suit le son
    return o


# ---------------------------------------------------------------- la bande de montage de chaque calque
def _put(x, k, v):
    if getattr(x, k) != v:
        setattr(x, k, v)
        return True
    return False


def _wire(scene, x, o, q=None):
    p = f'sequence_editor.strips_all["{x.name}"].volume'
    ad = scene.animation_data
    d = ad.drivers.find(p) if ad else None
    if d is None:
        d = scene.driver_add(p)
        for m in list(d.modifiers):
            d.modifiers.remove(m)
        d.driver.type = "SCRIPTED"
        d.driver.variables.new().name = "d"
        d.driver.expression = VOLUME
        if son_fondu.SUR in x:
            del x[son_fondu.SUR]
    t = d.driver.variables[0].targets[0]
    if t.id != o or t.data_path != PATH:
        t.id, t.data_path = o, PATH
    son_fondu.accorde(x, d, VOLUME, q)


def _heard(scene):
    """Calques qu'on entend : œil, solo, dossier ouvert seul"""
    from . import dossier, dossiers_lus
    hid, lone, dans = dossiers_lus.marked(scene, "ak_hide"), dossiers_lus.marked(scene, "ak_solo"), dossier.inside(scene)
    lone |= {o for o in scene.objects if o and o.ak_solo}
    inn = set(dans.all_objects) if dans else None
    return lambda o: o.ak_visible and o not in hid and (not lone or o in lone) and (inn is None or o in inn)


def steady(o, scene, a, b):
    """Image où commence le son, tant que la vidéo passe à sa vraie vitesse. None quand elle est ralentie, accélérée, retournée ou figée"""
    if abs(o.get("ak_stretch", 100) - 100) > .01 or abs(o.get("ak_fps0", o.get("ak_fps", 0)) - o.get("ak_fps", 0)) > .01:
        return None
    if "ak_remap" not in o:
        return round(o["ak_start"])
    from .temps_video import now
    fps = scene.render.fps / scene.render.fps_base
    D = [f - now(o, scene, f) * fps for f in {a, (a + b) // 2, b}]
    return round(D[0]) if max(D) - min(D) < .51 else None


def hushed(scene, objs):
    """Un son de ces calques se tait-il à cause d'un temps modifié ?"""
    from . import dossier, temps_lecture
    where = dossier.homes(scene)
    return any(o.get("ak_son") and (not son_ralenti.suit(o) and steady(o, scene, *T().span_of(o, scene)) is None or temps_lecture.slide(o, scene, where.get(o, [])) is None) for o in objs)


def settle(scene):
    """Met chaque bande d'accord avec son calque"""
    from . import dossier, temps_lecture
    L, se = [o for o in scene.objects if o and o.get("ak_son")], scene.sequence_editor
    old = {x.name: x for x in se.strips_all if x.name.startswith("ak_") and x.type == "SOUND"} if se else {}
    if not L and not old:
        return False
    t, se, done, heard = T(), se or scene.sequence_editor_create(), set(), _heard(scene)
    where = dossier.homes(scene)
    for o in L:
        if o.get("ak_sid") in done or not o.get("ak_sid"):                # un calque copié veut sa propre bande
            o["ak_sid"] = "ak_" + uuid.uuid4().hex[:12]
        sid, path = o["ak_sid"], bpy.path.abspath(o["ak_son"])
        done.add(sid)
        level(o)
        x = old.get(sid)
        a, b = (o.ak_entree, o.ak_sortie) if o.ak_duree else (scene.frame_start, scene.frame_end)
        z = steady(o, scene, a, b)
        refait = z is None and son_ralenti.suit(o)                        # sa vitesse change et on veut l'entendre quand même : un son refait pour elle
        if x is not None and (x.get("ak_de") != o["ak_son"] or not refait and son_ralenti.SIGNE in x):       # média remplacé, ou vitesse redevenue normale
            forget(scene, se, x)
            x = None
        if refait:
            x, z = son_ralenti.bande(scene, se, x, sid, o, a, b, forget), a
            if x is None:
                continue
        elif x is None:
            if not os.path.exists(path):
                continue
            used = {q.channel for q in se.strips_all}
            try:
                x = se.strips.new_sound(sid, path, next(c for c in range(1, 129) if c not in used), 1)
            except (RuntimeError, StopIteration):
                continue
            x.name, x["ak_de"] = sid, o["ak_son"]
        n = max(1, round(x.content_duration))
        q = son_fondu.places(o, max(a, z), min(b + 1, z + n)) if z is not None else None
        steps = temps_lecture.slide(o, scene, where.get(o, []))
        for d, k in steps or () if z is not None else ():                        # la durée de ses dossiers le coupe aussi ; un dossier remappé qui garde sa vitesse le décale
            a, b, z = a - d, b - d, z - d
            q = q and (q[0] - d, q[1] - d, *q[2:])
            if k and k.ak_duree:
                a, b = max(a, k.ak_entree), min(b, k.ak_sortie)
        _wire(scene, x, o, q)
        a, b = (max(a, z), min(b + 1, z + n)) if z is not None else (0, 0)
        off = b <= a or not heard(o) or z is None or steps is None        # ralenti, retourné ou figé : muet
        _put(x, "mute", off)
        if b > a and (round(x.content_start), x.left_handle, x.right_handle) != (z, a, b):
            x.content_start = z
            if a >= x.right_handle:
                x.right_handle, x.left_handle = b, a
            else:
                x.left_handle, x.right_handle = a, b
    for sid, x in old.items():
        if sid not in done:
            forget(scene, se, x)
    return False


def bords(o, scene):
    """(première image, image d'après la dernière) où ce calque a du son, au temps du calque, ou None s'il se tait"""
    se, (a, b) = scene.sequence_editor, T().span_of(o, scene)
    x = se.strips_all.get(o.get("ak_sid") or "") if se else None
    z = None if x is None else a if son_ralenti.suit(o) else steady(o, scene, a, b)
    q = z is not None and (max(a, z), min(b + 1, z + max(1, round(x.content_duration))))
    return q if q and q[1] > q[0] else None


def fondus(o, scene):
    """Les fondus de ce calque à leur place dans son temps, ou None"""
    q = bords(o, scene) if son_fondu.a(o) else None
    return son_fondu.places(o, *q) if q else None


def forget(scene, se, x):
    scene.driver_remove(f'sequence_editor.strips_all["{x.name}"].volume')
    se.strips.remove(x)


# ---------------------------------------------------------------- forme d'onde
def _measure():
    """Les crêtes se calculent hors du dessin, un fichier à la fois"""
    import aud
    import numpy as np
    if not _todo:
        return None
    key = _todo.pop()
    try:
        s = aud.Sound(key[0])
        d = np.abs(s.data())
        d = d.max(axis=1) if d.ndim > 1 else d
        n = max(1, int(s.specs[0] / RATE))
        d = np.pad(d, (0, -len(d) % n)).reshape(-1, n).max(axis=1)
        _peaks[key] = (s.specs[0] / n, d)
    except Exception:
        _peaks[key] = None
    if T():
        T().redraw()
    return .01 if _todo else None


def peaks(path):
    path = bpy.path.abspath(path)
    try:
        key = path, os.path.getmtime(path)
    except OSError:
        return None
    if key not in _peaks and key not in _todo:
        _todo.append(key)
        if not bpy.app.timers.is_registered(_measure):
            bpy.app.timers.register(_measure, first_interval=.01)
    return _peaks.get(key)


def draw(p, o, scene, X, x0, x1, b0, b1, width, color, step):
    """La forme d'onde dans la barre du calque"""
    q = peaks(o["ak_son"])
    if not q:
        return
    rate, d = q
    ppf, sec = X(1) - X(0), scene.render.fps_base / scene.render.fps
    cy, h, x = (b0 + b1) / 2, (b1 - b0) / 2 - 1, max(x0 + step * 3, 0)
    k, z = sec / max(ppf, 1e-6) * rate, X(o["ak_start"])
    end = min(x1 - step * 3, width)
    if son_ralenti.suit(o):                             # la forme d'onde s'étire avec le temps du calque
        a = round((x - X(0)) / ppf) - 1
        lu = son_ralenti.instants(o, scene, a, a + int((end - x) / ppf) + 3) if end > x else [0, 0]

        def ici(x):
            q = max(0.0, min((x - X(0)) / ppf - a, len(lu) - 1.001))
            return (lu[int(q)] + (lu[int(q) + 1] - lu[int(q)]) * (q % 1)) * rate
    else:
        ici = lambda x: (x - z) * k
    q = fondus(o, scene)
    while x < end:
        i, j = sorted((int(ici(x)), int(ici(x + step))))
        if 0 <= i < len(d):
            v = max(.04, min(1.0, float(d[i:max(j, i + 1)].max()))) * h * son_fondu.gain(q, (x - X(0)) / ppf)
            p.rect(x, cy - v, x + step * .62, cy + v, color)
        x += step


# ---------------------------------------------------------------- réglages
def _get(o):
    return o.get("ak_db", 0.0)


def _set(o, v):
    level(o)
    o["ak_db"] = max(LOW, min(HIGH, v))
    o.update_tag()
    if T():
        T().key_if_animated(bpy.context, o, PATH, None)


class AK_OT_reveal_sound(bpy.types.Operator):
    "Afficher le niveau du son dans la timeline (L)"
    bl_idname = "nemo_kit.reveal_sound"
    bl_label = "Niveaux audio"

    def execute(self, context):
        t = T()
        L = [o for o in t.picked_layers(context) if o.get("ak_son")] if t and in_comp(context.scene) else []
        if not L:
            return {"PASS_THROUGH"}
        same = all(t.shown(o) == [PATH] for o in L)
        for o in L:
            t.show(o, [] if same else [PATH])
        t.redraw()
        return {"FINISHED"}


def register():
    bpy.types.Object.ak_niveau = bpy.props.FloatProperty(name="Niveau", get=_get, set=_set, min=LOW, max=HIGH, soft_min=-48, soft_max=12, precision=1, step=50)
    bpy.utils.register_class(AK_OT_reveal_sound)


def unregister():
    if bpy.app.timers.is_registered(_measure):
        bpy.app.timers.unregister(_measure)
    bpy.utils.unregister_class(AK_OT_reveal_sound)
    del bpy.types.Object.ak_niveau
