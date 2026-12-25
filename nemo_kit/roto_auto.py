"""Le détourage d'un clic, comme le Roto Brush d'After : cliquer un sujet, il est suivi sur toute la vidéo et le fond s'en va.
Le résultat est un cache ordinaire : une suite de masques, posée sur un calque caché qui suit la vidéo. Contour progressif, inversion et retouches passent par ce cache."""
import math
import os
import shutil
import traceback
from functools import partial
import bpy
import gpu
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from . import footage, mattes, rangement, roto_moteur, temps_video, track_points, video_branche
from .caches import target
from .film import Echec, Film
from .fx_noeuds import image_node
from .gfx import Pen, text
from .pixels import safe
from .reperes import T, comp_view, in_comp, partout, voisine
from .rulers import rgb
from .style import ACCENT, BG, DIM, TEXT, rgb as encre

MARQUE = "ak_detourage"                                 # sur le calque des masques : il vient d'ici
_etat, _poignee, _dit = {}, None, set()
_trouve = {}                                            # les masques finis, jusqu'à ce que AK_OT_roto_ecrit les pose


def source(o):
    """Le calque dont on peut détourer l'image : une vidéo, une suite ou une image fixe"""
    if not o or not o.get("ak_calque"):
        return None
    n = image_node(o)
    return track_points.video(o) or (o if n and n.image and n.image.source == "FILE" else None)


def _redessine(context):
    for a in partout(context):
        if a.type == "VIEW_3D":
            a.tag_redraw()


def _range(src):
    """Où ranger les masques : à côté du projet, sinon avec les réglages du kit"""
    racine = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else rangement.dossier("detourages")
    for base in (racine, rangement.dossier("detourages")):
        for i in range(1, 1000):
            d = os.path.join(base, f"{safe(src.name, 'video')} - détourage" + (f" {i}" if i > 1 else ""))
            try:
                os.makedirs(d)
                return d
            except FileExistsError:
                continue
            except OSError:                             # projet dans un dossier protégé
                break
    raise Echec("Impossible d'écrire les masques à côté du projet")


def pose(context, src, d, k, facteur):
    """Les masques deviennent le cache de la vidéo. k : un numéro qui existe ; facteur : une case du masque en pixels de la vidéo"""
    s, fixe = context.scene, image_node(src).image.source == "FILE"
    for i in reversed([i for i, q in enumerate(src.ak_mattes) if target(q) and target(q).get(MARQUE)]):      # l'ancien détourage laisse la place ; ses fichiers restent
        x = target(src.ak_mattes[i])
        mattes.free(src, i)
        bpy.data.objects.remove(x, do_unlink=True)
    x = footage.add_image(context, os.path.join(d, f"m_{k:05d}.png"), not fixe)
    x.name, x[MARQUE], x["ak_lien"] = src.name + " – détourage", 1, 1
    if not fixe:
        for n in ("ak_start", "ak_n", "ak_fps", "ak_stretch"):
            x[n] = src[n]
        x["ak_first"] = 1                               # les masques portent le numéro de l'image de la vidéo
        if "ak_remap" in src:                           # vidéo remappée : le masque lit le même instant
            x["ak_remap"] = float(src["ak_remap"])
            f = x.driver_add(temps_video.PATH).driver
            v = f.variables.new()
            v.targets[0].id, v.targets[0].data_path = src, temps_video.PATH
            f.type = "AVERAGE"
        video_branche.bind(x, s)
    x.parent, x.location, x.rotation_euler, x.scale = src, (0, 0, 0), (0, 0, 0), (facteur, facteur, 1)
    if src.ak_duree:
        T().give_span(x, s)
        T().set_span(x, src.ak_entree, src.ak_sortie)
    pb = mattes.give(context, src, x, "LUMA")
    T().pick(context, [src])
    if pb:
        raise Echec(pb)
    return x


class AK_OT_roto_auto(bpy.types.Operator):
    "Détourer un sujet : le cliquer dans l'image, le fond s'en va sur toute la vidéo. Maj+clic : réunir plusieurs sujets, puis Entrée. Échap pour arrêter"
    bl_idname = "nemo_kit.roto_auto"
    bl_label = "Détourer le sujet"
    bl_options = {"REGISTER"}                           # c'est AK_OT_roto_ecrit qui change la compo, et qui s'annule

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and not _etat and not bpy.app.background and source(context.object) is not None

    def invoke(self, context, event):
        pb = roto_moteur.pret()
        if pb:
            self.report({"WARNING"}, pb)
            return {"CANCELLED"}
        if not comp_view(context):
            vue = voisine(context, "VIEW_3D")
            if vue is None:
                return {"CANCELLED"}
            with context.temp_override(**vue):
                return bpy.ops.nemo_kit.roto_auto("INVOKE_DEFAULT") if comp_view(bpy.context) else {"CANCELLED"}
        src, s = source(context.object), context.scene
        img = image_node(src).image
        self.src, self.travail, self.film = src.name, roto_moteur.Travail(), None
        try:
            if img.source == "FILE":
                self.K, self.ici = [1], 1
            else:
                K = track_points.table(src, s).values()
                self.K, self.ici = list(range(min(K), max(K) + 1)), track_points.here(src, s)
            self.film = Film(img, roto_moteur.COTE, int(src.get("ak_first", 1)))
            a = self.film.lit(self.ici)
            self.sam = roto_moteur.choisi() is not None
            if not self.sam:
                roto_moteur.ecrit(a, os.path.join(self.travail.images, f"{self.ici:05d}.jpg"))
                self.travail.vision([self.ici])
        except (Echec, OSError, RuntimeError) as e:
            self.ferme(context)
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        _etat.update(src=self.src, region=context.region.as_pointer(), M=None, choix=set(), points=[], sous=None, part=None, image=s.frame_current)
        if self.sam:
            _etat["M"] = []
        self.gen, self.sortie = None, None
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window.cursor_modal_set("CROSSHAIR")
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def place(self, context, event):
        """Le point de l'image sous la souris, de 0 à 1 depuis le bas à gauche, ou None"""
        o, r, r3 = bpy.data.objects[self.src], context.region, context.region_data
        xy = event.mouse_region_x, event.mouse_region_y
        i = o.matrix_world.inverted_safe()
        p, d = i @ region_2d_to_origin_3d(r, r3, xy), i.to_3x3() @ region_2d_to_vector_3d(r, r3, xy)
        if abs(d.z) < 1e-9:
            return None
        q, (lo, hi) = p - d * (p.z / d.z), track_points.frame(o)
        u, v = (q.x - lo[0]) / (hi[0] - lo[0]), (q.y - lo[1]) / (hi[1] - lo[1])
        return (u, v) if 0 <= u < 1 and 0 <= v < 1 else None

    def sujet(self, uv):
        """Le rang du sujet à cet endroit, ou None"""
        for i, (m, _t) in enumerate(_etat["M"] or ()):
            if m[int(uv[1] * m.shape[0]), int(uv[0] * m.shape[1])] > .5:
                return i
        return None

    def modal(self, context, event):
        try:
            r = self.pas(context, event)
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            r = {"CANCELLED"}
        except Exception:
            self.ferme(context)
            raise
        if r not in ({"RUNNING_MODAL"}, {"PASS_THROUGH"}):
            self.ferme(context)
        return r

    def pas(self, context, event):
        e = _etat
        if event.type == "ESC" and event.value == "PRESS":
            return {"CANCELLED"}
        if event.type == "TIMER":
            if self.gen:
                try:
                    e["part"] = next(self.gen)
                except StopIteration:
                    _trouve.update(scene=context.scene.name, src=self.src, d=self.sortie, k=self.ici, facteur=self.film.k, n=len(self.K))
                    self.sortie = None                  # gardés : la compo va s'en servir
                    bpy.app.timers.register(partial(_ecrit, context.window), first_interval=.01)
                    return {"FINISHED"}
                context.area.tag_redraw()
            elif e["M"] is None:
                L = self.travail.rendu(self.ici)
                if L is not None:
                    e["M"] = [(m, _teinte(m)) for m in map(roto_moteur.relit, L)]
                    if not L:
                        raise Echec("Aucun sujet ne se détache dans cette image : essayer à un autre moment de la vidéo")
                    context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"}:
            return {"PASS_THROUGH"}
        if self.gen or e["M"] is None:
            return {"RUNNING_MODAL"}
        if event.type == "MOUSEMOVE":
            uv = self.place(context, event)
            e["sous"] = self.sujet(uv) if uv else None
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "PRESS":
            uv = self.place(context, event)
            if uv is None:
                return {"RUNNING_MODAL"}
            if self.sam:
                e["points"].append([uv[0], 1 - uv[1], int(not event.alt)])
            else:
                i = self.sujet(uv)
                if i is None:
                    self.report({"INFO"}, "Pas de sujet à cet endroit : viser une zone éclairée")
                    return {"RUNNING_MODAL"}
                e["choix"] ^= {i}
            context.area.tag_redraw()
            if not event.shift and not event.alt:
                self.commence()
        elif event.type in {"RET", "NUMPAD_ENTER"} and event.value == "PRESS":
            self.commence()
        return {"RUNNING_MODAL"}

    def commence(self):
        e = _etat
        if not (any(p[2] for p in e["points"]) if self.sam else e["choix"]):
            return
        sujet = None if self.sam else np.max([e["M"][i][0] for i in e["choix"]], 0)
        self.sortie, e["part"] = _range(bpy.data.objects[self.src]), 0.0
        self.gen = roto_moteur.detoure(self.travail, self.film, self.K, self.ici, sujet, e["points"], self.sortie)

    def ferme(self, context):
        if getattr(self, "gen", None):
            self.gen.close()
        if getattr(self, "sortie", None):               # arrêté en route : ces masques, écrits ici, ne servent à personne
            shutil.rmtree(self.sortie, ignore_errors=True)
        self.travail.ferme()
        if self.film:
            self.film.ferme()
        if getattr(self, "timer", None):
            context.window_manager.event_timer_remove(self.timer)
            context.window.cursor_modal_restore()
        _etat.clear()
        T().redraw()
        _redessine(context)

    def cancel(self, context):
        self.ferme(context)


def _ecrit(fenetre):
    """Juste après le détourage : la compo ne change pas pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.roto_ecrit.poll():
                bpy.ops.nemo_kit.roto_ecrit("EXEC_DEFAULT", True)
    if _trouve:                                         # la compo a changé entre-temps : ces masques, écrits ici, ne servent à personne
        shutil.rmtree(_trouve["d"], ignore_errors=True)
        _trouve.clear()


class AK_OT_roto_ecrit(bpy.types.Operator):
    "Faire des masques qu'on vient de calculer le cache de la vidéo"
    bl_idname = "nemo_kit.roto_ecrit"
    bl_label = "Détourer le sujet"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_trouve) and context.mode == "OBJECT" and context.scene.name == _trouve["scene"] and _trouve["src"] in context.scene.objects

    def execute(self, context):
        q = dict(_trouve)
        try:
            pose(context, context.scene.objects[q["src"]], q["d"], q["k"], q["facteur"])
        except (Echec, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        _trouve.clear()
        self.report({"INFO"}, f"Sujet détouré, {q['n']} images")
        T().redraw()
        _redessine(context)
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _teinte(m):
    """Le masque en couleur, pour la carte graphique"""
    a = np.zeros((*m.shape, 4), np.float32)
    a[..., :3], a[..., 3] = rgb(ACCENT)[:3], m
    return gpu.types.GPUTexture((m.shape[1], m.shape[0]), format="RGBA16F", data=gpu.types.Buffer("FLOAT", a.size, a.ravel()))


def _calque(t, coins, force):
    sh = gpu.shader.from_builtin("IMAGE_COLOR")
    b = batch_for_shader(sh, "TRI_FAN", {"pos": coins, "texCoord": ((0, 0), (1, 0), (1, 1), (0, 1))})
    gpu.state.blend_set("ALPHA")
    sh.bind()
    sh.uniform_sampler("image", t)
    sh.uniform_float("color", (1, 1, 1, force))
    b.draw(sh)


def _dessine(c, r):
    e, t = _etat, T()
    o, p, px = bpy.data.objects.get(e["src"]), Pen(), t.px
    if o is None:
        return
    if e["part"] is None and c.scene.frame_current == e["image"]:
        lo, hi = track_points.frame(o)
        coins = [location_3d_to_region_2d(r, c.region_data, o.matrix_world @ Vector((x, y, 0))) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
        if all(coins):
            for i, (_m, tex) in enumerate(e["M"] or ()):
                if i in e["choix"] or i == e["sous"]:
                    _calque(tex, coins, .6 if i in e["choix"] else .4)
            for u, v, plus in e["points"]:
                q = coins[0] + (coins[1] - coins[0]) * u + (coins[3] - coins[0]) * (1 - v)
                p.dot(*q, px(5), rgb("3FCB62" if plus else "E5484D"), rgb("FFFFFF"), px(1.5))
    k, w, h = e["part"], px(340), px(52)
    x, y = (r.width - w) / 2, px(24)
    p.rect(x, y, x + w, y + h, rgb(BG), px(10), rgb(DIM, .35), 1)
    if k is not None:
        p.rect(x + px(16), y + px(12), x + w - px(16), y + px(16), rgb(DIM, .3), px(2))
        p.rect(x + px(16), y + px(12), x + px(16) + (w - px(32)) * max(k, .01), y + px(16), rgb(ACCENT), px(2))
    p.flush()
    titre = "Recherche des sujets…" if e["M"] is None else "Cliquer le sujet à garder" if k is None else "Détourage"
    text(x + px(16), y + px(28), titre, px(12), encre(TEXT))
    if k is None:
        text(x + px(16), y + px(11), "Maj+clic : en réunir plusieurs, puis Entrée   ·   Échap : renoncer", px(10), encre(DIM))
    else:
        text(x + w - px(16), y + px(28), f"{math.floor(k * 100)} %  ·  Échap : arrêter", px(11), encre(DIM), right=True)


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


FIND = [("Détourer le sujet", "Roto Brush, rotobrush, détourage automatique, supprimer le fond, remove background, magic mask, SAM 2", "nemo_kit.roto_auto", {}, 0)]


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_roto_auto)
    bpy.utils.register_class(AK_OT_roto_ecrit)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    bpy.utils.unregister_class(AK_OT_roto_ecrit)
    bpy.utils.unregister_class(AK_OT_roto_auto)
