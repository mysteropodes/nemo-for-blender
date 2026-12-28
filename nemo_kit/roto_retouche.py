"""Retoucher un détourage au pinceau : ce qu'on ajoute ou retire sur une image suit le sujet sur les images voisines.
Pendant l'outil, rien ne change dans la compo. Entrée écrit une nouvelle suite de masques à côté de l'ancienne : annuler revient à l'ancienne."""
import os
import shutil
import traceback
from collections import OrderedDict
from functools import partial
import bpy
import gpu
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from . import progres_vue, roto_moteur, suivi_zone, track_points
from .caches import target
from .film import Echec, Film
from .fx_noeuds import image_node
from .gfx import Pen
from .pixels import relit as recharge
from .reperes import T, comp_view, in_comp, partout, voisine
from .roto_auto import MARQUE, _range
from .rulers import rgb
from .style import ACCENT

PORTEES = (0, 5, 12, 25, 50, 100, 100000)               # images corrigées de chaque côté
_regle = {"rayon": 24.0, "portee": 3}                   # gardés d'une retouche à l'autre
_etat, _pret, _poignee, _dit = {}, {}, None, set()


def masques_de(o):
    """Le calque des masques d'une vidéo détourée, ou None"""
    x = next((target(q) for q in getattr(o, "ak_mattes", ()) if target(q) and target(q).get(MARQUE)), None) if o else None
    n = image_node(x) if x else None
    return x if n and n.image and os.path.basename(n.image.filepath).startswith("m_") else None


def _dossier(x):
    img = image_node(x).image
    return os.path.dirname(bpy.path.abspath(img.filepath, library=img.library))


# ---------------------------------------------------------------- un coup de pinceau
def touche(a, p, q, r):
    """Un trait rond de p à q sur l'image a, au bord adouci"""
    h, w = a.shape
    x0, x1 = int(max(0, min(p[0], q[0]) - r - 2)), int(min(w, max(p[0], q[0]) + r + 3))
    y0, y1 = int(max(0, min(p[1], q[1]) - r - 2)), int(min(h, max(p[1], q[1]) + r + 3))
    if x0 >= x1 or y0 >= y1:
        return
    X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    d = np.subtract(q, p)
    t = np.clip(((X - p[0]) * d[0] + (Y - p[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
    a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], np.clip(r + .5 - np.hypot(X - p[0] - d[0] * t, Y - p[1] - d[1] * t), 0, 1))


class Coup:
    """Une retouche : sa forme à l'image k, ajoutée ou retirée, et où elle passe sur les autres images"""

    def __init__(self, k, plus, forme):
        self.k, self.plus, self.forme, self.M, self.perdu = k, plus, forme, {k: np.eye(3)}, []

    def sur(self, m, k):
        """Le masque m de l'image k, une fois retouché"""
        if k not in self.M:
            return m
        f = self.forme if k == self.k else suivi_zone.place(self.M[k], self.forme)
        return np.maximum(m, f) if self.plus else np.minimum(m, 1 - f)

    def suit(self, lit, masque, K, portee):
        """Générateur : suit la retouche sur les images voisines"""
        i, g = K.index(self.k), lit(self.k)
        zone, sujet = self.forme > .5, masque > .5
        # ce qu'on ajoute appartient au sujet, ce qu'on retire au fond : les détails de l'autre côté du bord mèneraient ailleurs
        propre = zone & suivi_zone.etend(sujet, 2) if self.plus else zone
        for suite in (K[i + 1:i + 1 + portee], K[max(0, i - portee):i][::-1]):
            z = suivi_zone.Zone(g, propre, sujet if self.plus else None)
            for k in suite:
                M = z.avance(lit(k))
                if M is None:
                    self.perdu.append(k)
                    break
                self.M[k] = M
                yield


class Seance:
    """La vidéo, ses masques et les retouches en cours"""

    def __init__(self, src, x, scene):
        img = image_node(src).image
        self.film, self.d = Film(img, roto_moteur.COTE, int(src.get("ak_first", 1))), _dossier(x)
        self.tab = None if img.source == "FILE" else track_points.table(src, scene)
        self.K = sorted({k for k in (self.tab.values() if self.tab else [1]) if os.path.exists(self.fichier(k))})
        self.coups, self.file, self.gris, self.m = [], [], OrderedDict(), (None, None)
        if not self.K:
            self.film.ferme()
            raise Echec("Les fichiers de ce détourage ne sont plus là : le refaire")

    def fichier(self, k):
        return os.path.join(self.d, f"m_{k:05d}.png")

    def lit(self, k):
        if k not in self.gris:
            self.gris[k] = suivi_zone.gris(self.film.lit(k))
            while len(self.gris) > 6:
                self.gris.popitem(last=False)
        return self.gris[k]

    def brut(self, k):
        if self.m[0] != k:
            m = roto_moteur.relit(self.fichier(k))
            if m.shape != (self.film.lh, self.film.lw):
                raise Echec("Ce détourage n'a pas la taille de la vidéo : le refaire")
            self.m = k, m
        return self.m[1]

    def masque(self, k):
        m = self.brut(k)
        for c in self.coups:
            m = c.sur(m, k)
        return m

    def ajoute(self, k, plus, forme, portee):
        c = Coup(k, plus, forme)
        self.coups.append(c)
        self.file.append((c, c.suit(self.lit, self.masque(k), self.K, portee)))

    def avance(self):
        """Un pas de calcul → en reste-t-il ?"""
        while self.file:
            try:
                next(self.file[0][1])
                return True
            except StopIteration:
                self.file.pop(0)
        return False

    def ote(self):
        if self.coups:
            c = self.coups.pop()
            self.file = [q for q in self.file if q[0] is not c]

    def ecrit(self, d):
        """Générateur : la nouvelle suite de masques dans d. Les images sans retouche sont recopiées telles quelles"""
        L = sorted(n for n in os.listdir(self.d) if n.startswith("m_") and n.endswith(".png"))
        change = {f"m_{k:05d}.png": k for c in self.coups for k in c.M}
        for i, n in enumerate(L):
            if n in change:
                m = self.masque(change[n])
                roto_moteur.ecrit(np.dstack([m, m, m, np.ones_like(m)]), os.path.join(d, n), "PNG")
            else:
                shutil.copyfile(os.path.join(self.d, n), os.path.join(d, n))
            yield (i + 1) / len(L)


# ---------------------------------------------------------------- l'outil
class AK_OT_roto_retouche(bpy.types.Operator):
    "Retoucher le détourage au pinceau : peindre pour garder, Alt pour enlever. La retouche suit le sujet sur les images voisines"
    bl_idname = "nemo_kit.roto_retouche"
    bl_label = "Retoucher le détourage"
    bl_options = {"REGISTER"}                           # c'est AK_OT_roto_retouche_ecrit qui change la compo, et qui s'annule

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and not _etat and not bpy.app.background and masques_de(context.object) is not None

    def invoke(self, context, event):
        if not comp_view(context):
            vue = voisine(context, "VIEW_3D")
            if vue is None:
                return {"CANCELLED"}
            with context.temp_override(**vue):
                return bpy.ops.nemo_kit.roto_retouche("INVOKE_DEFAULT") if comp_view(bpy.context) else {"CANCELLED"}
        src = context.object
        try:
            self.s = Seance(src, masques_de(src), context.scene)
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        self.src, self.trait, self.sortie, self.gen = src.name, None, None, None
        _etat.update(src=self.src, region=context.region.as_pointer(), s=self.s, souris=None, tex=None, vu=None, part=None, alt=False)
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window.cursor_modal_set("PAINT_CROSS")
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def ici(self, context):
        return _image(self.s, context.scene.frame_current)

    def place(self, context, event):
        """La case du masque sous la souris"""
        o, r, r3, xy = bpy.data.objects[self.src], context.region, context.region_data, (event.mouse_region_x, event.mouse_region_y)
        i = o.matrix_world.inverted_safe()
        p, d = i @ region_2d_to_origin_3d(r, r3, xy), i.to_3x3() @ region_2d_to_vector_3d(r, r3, xy)
        if abs(d.z) < 1e-9:
            return None
        q, (lo, hi) = p - d * (p.z / d.z), track_points.frame(o)
        return (q.x - lo[0]) / (hi[0] - lo[0]) * self.s.film.lw, (q.y - lo[1]) / (hi[1] - lo[1]) * self.s.film.lh

    def modal(self, context, event):
        try:
            r = self.pas(context, event) if self.src in context.scene.objects else {"CANCELLED"}
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            r = {"CANCELLED"}
        except Exception:
            self.ferme(context)
            raise
        if r not in ({"RUNNING_MODAL"}, {"PASS_THROUGH"}):
            self.ferme(context)
        return r

    def temps(self, context):
        """Le calcul avance entre deux gestes"""
        e = _etat
        if self.gen:
            try:
                e["part"] = next(self.gen)
            except StopIteration:
                perdu = sum(bool(c.perdu) for c in self.s.coups)
                _pret.update(scene=context.scene.name, src=self.src, d=self.sortie, n=len({k for c in self.s.coups for k in c.M}), perdu=perdu)
                self.sortie = None                      # gardée : la compo va s'en servir
                bpy.app.timers.register(partial(_ecrit, context.window), first_interval=.01)
                return {"FINISHED"}
            context.area.tag_redraw()
        elif self.trait is None and self.s.file:
            self.s.avance()
            e["vu"] = None
            context.area.tag_redraw()
        elif e["part"] is not None and not self.s.file:                 # Entrée attendait la fin du suivi
            self.sortie = _range(bpy.data.objects[self.src])
            self.gen = self.s.ecrit(self.sortie)
        return {"RUNNING_MODAL"}

    def pas(self, context, event):
        e, r = _etat, context.region
        if event.type == "ESC" and event.value == "PRESS":
            return {"CANCELLED"}
        if event.type == "TIMER":
            return self.temps(context)
        if e["part"] is not None:
            return {"RUNNING_MODAL"}
        dans = 0 <= event.mouse_region_x < r.width and 0 <= event.mouse_region_y < r.height
        if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"} or not dans and self.trait is None and event.type in {"LEFTMOUSE", "MOUSEMOVE"}:
            e["souris"] = None
            return {"PASS_THROUGH"}                     # la timeline reste libre : on y change d'image
        e["alt"] = event.alt if self.trait is None else e["alt"]
        context.area.tag_redraw()
        if event.type == "MOUSEMOVE":
            e["souris"] = event.mouse_region_x, event.mouse_region_y
            q = self.place(context, event) if self.trait else None
            if q:
                touche(self.trait["forme"], self.trait["p"], q, _regle["rayon"])
                self.trait["p"], e["vu"] = q, None
        elif event.type == "LEFTMOUSE" and event.value == "PRESS":
            q, k = self.place(context, event), self.ici(context)
            if q is None or k is None:
                self.report({"INFO"}, "Se placer sur une image détourée")
                return {"RUNNING_MODAL"}
            self.trait = {"p": q, "forme": np.zeros((self.s.film.lh, self.s.film.lw), np.float32), "k": k, "plus": not event.alt}
            touche(self.trait["forme"], q, q, _regle["rayon"])
            e["trait"], e["vu"] = self.trait, None
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE" and self.trait:
            t, self.trait = self.trait, None
            e["trait"], e["vu"] = None, None
            if t["forme"].any():
                self.s.ajoute(t["k"], t["plus"], t["forme"], PORTEES[_regle["portee"]])
        elif event.value == "PRESS" and self.trait is None:
            return self.touche(context, event)
        return {"RUNNING_MODAL"}

    def touche(self, context, event):
        g, c = event.type, event.unicode
        if g in {"RET", "NUMPAD_ENTER"}:
            if not self.s.coups:
                return {"CANCELLED"}
            _etat["part"] = 0.0
        elif g in {"LEFT_ARROW", "RIGHT_ARROW"}:
            context.scene.frame_set(context.scene.frame_current + (1 if g == "RIGHT_ARROW" else -1) * (10 if event.shift else 1))
            for a in partout(context):
                a.tag_redraw()
        elif g in {"UP_ARROW", "DOWN_ARROW"}:
            _regle["portee"] = min(max(_regle["portee"] + (1 if g == "UP_ARROW" else -1), 0), len(PORTEES) - 1)
        elif c in {"+", "]", "="} or g == "NUMPAD_PLUS":
            _regle["rayon"] = min(_regle["rayon"] * 1.25, 400)
        elif c in {"-", "["} or g == "NUMPAD_MINUS":
            _regle["rayon"] = max(_regle["rayon"] / 1.25, 1.5)
        elif g == "Z" and (event.ctrl or event.oskey):
            self.s.ote()
            _etat["vu"] = None
        return {"RUNNING_MODAL"}

    def ferme(self, context):
        if self.gen:
            self.gen.close()
        if self.sortie:                                 # arrêté en route : ces masques, écrits ici, ne servent à personne
            shutil.rmtree(self.sortie, ignore_errors=True)
        self.s.file.clear()
        self.s.film.ferme()
        context.window_manager.event_timer_remove(self.timer)
        context.window.cursor_modal_restore()
        _etat.clear()
        for a in partout(context):
            a.tag_redraw()

    def cancel(self, context):
        self.ferme(context)


def _ecrit(fenetre):
    """Juste après l'outil : la compo ne change pas pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.roto_retouche_ecrit.poll():
                bpy.ops.nemo_kit.roto_retouche_ecrit("EXEC_DEFAULT", True)
    if _pret:                                           # la compo a changé entre-temps
        shutil.rmtree(_pret["d"], ignore_errors=True)
        _pret.clear()


class AK_OT_roto_retouche_ecrit(bpy.types.Operator):
    "Poser les masques retouchés sur la vidéo"
    bl_idname = "nemo_kit.roto_retouche_ecrit"
    bl_label = "Retoucher le détourage"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_pret) and context.scene.name == _pret["scene"] and masques_de(context.scene.objects.get(_pret["src"])) is not None

    def execute(self, context):
        q = dict(_pret)
        n = image_node(masques_de(context.scene.objects[q["src"]]))
        n.image.filepath = os.path.join(q["d"], os.path.basename(n.image.filepath))
        recharge(n.image)
        _pret.clear()
        dit = bpy.app.translations.pgettext_rpt
        if q["perdu"]:
            self.report({"WARNING"}, dit("Détourage retouché sur {0} images. Une retouche s'est arrêtée où le sujet se perd : continuer à partir de là").format(q["n"]))
        else:
            self.report({"INFO"}, dit("Détourage retouché sur {0} images").format(q["n"]))
        T().redraw()
        for a in partout(context):
            a.tag_redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _image(s, f):
    """L'image de la vidéo montrée à l'image f de la compo, si elle est détourée"""
    k = s.tab.get(f) if s.tab else 1
    return k if k in s.K else None


def _peint(e, k):
    """L'image d'origine, assombrie là où le détourage l'enlève : on voit ce qu'il manque"""
    s, t = e["s"], e.get("trait")
    if e.get("fond", (None,))[0] != k:
        e["fond"] = k, s.film.lit(k)
    m = s.masque(k)
    if t and t["k"] == k:
        m = np.maximum(m, t["forme"]) if t["plus"] else np.minimum(m, 1 - t["forme"])
    a, m = e["fond"][1].copy(), m[..., None]
    a[..., :3] = a[..., :3] * (.22 + .78 * m) + np.array((.30, .03, .06), np.float32) * (1 - m)
    a[..., 3] = 1
    e["tex"] = gpu.types.GPUTexture((s.film.lw, s.film.lh), format="RGBA16F", data=gpu.types.Buffer("FLOAT", a.size, a.astype(np.float32).ravel()))
    e["vu"] = k


def _dessine(c, r):
    e, o = _etat, bpy.data.objects.get(_etat["src"])
    k = _image(e["s"], c.scene.frame_current)
    if o is None:
        return
    lo, hi = track_points.frame(o)
    coins = [location_3d_to_region_2d(r, c.region_data, o.matrix_world @ Vector((x, y, 0))) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
    if k is not None and all(coins):
        if e["vu"] != k:
            _peint(e, k)
        sh = gpu.shader.from_builtin("IMAGE")
        b = batch_for_shader(sh, "TRI_FAN", {"pos": coins, "texCoord": ((0, 0), (1, 0), (1, 1), (0, 1))})
        gpu.state.blend_set("NONE")
        sh.bind()
        sh.uniform_sampler("image", e["tex"])
        b.draw(sh)
        gpu.state.blend_set("ALPHA")
        if e["souris"]:
            p, ray = Pen(), _regle["rayon"] * (coins[1] - coins[0]).length / e["s"].film.lw
            p.dot(*e["souris"], ray, (0, 0, 0, 0), rgb("E5484D" if e["alt"] else ACCENT), T().px(1.5))
            p.flush()
    dit, n = bpy.app.translations.pgettext_iface, PORTEES[_regle["portee"]]
    if e["part"] is not None:
        progres_vue.montre(r, "Retouche du détourage", "Échap : arrêter", e["part"], 470)
        return
    ou = dit("cette image seulement") if n == 0 else dit("toute la vidéo") if n > 9999 else dit("{0} images de chaque côté").format(n)
    titre = dit("Peindre pour garder, Alt pour enlever") + "   ·   " + ou + (" …" if e["s"].file else "")
    progres_vue.montre(r, titre, "↑ ↓ : nombre d'images   ·   + − : pinceau   ·   ← → : image   ·   Entrée : valider   ·   Échap", None, 470)


def _draw():
    c = bpy.context
    if not _etat or c.region.as_pointer() != _etat["region"]:
        return
    try:
        _dessine(c, c.region)
    except Exception:                                   # une erreur de dessin se dit une fois, et ne casse pas la vue
        t = traceback.format_exc()
        if t not in _dit:
            _dit.add(t)
            print(t)


FIND = [("Retoucher le détourage", "refine roto, roto brush, corriger le détourage, pinceau, refine edge, masque", "nemo_kit.roto_retouche", {}, 0)]


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_roto_retouche)
    bpy.utils.register_class(AK_OT_roto_retouche_ecrit)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    _pret.clear()
    bpy.utils.unregister_class(AK_OT_roto_retouche_ecrit)
    bpy.utils.unregister_class(AK_OT_roto_retouche)
