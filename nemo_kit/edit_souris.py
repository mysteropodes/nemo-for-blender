"""La souris dans le mode Edit : choisir, tirer, rogner, couper, relier, tracer une zone, se promener. Un geste se voit pendant qu'on le fait, et ne compte qu'au relâcher"""
import math
import time
import bpy
from . import edit_clips as ec, edit_faire as F, edit_fondu, edit_mode as M, edit_outils as O, edit_range as er, edit_sons as N, edit_sous as S
from .edit_film import POSE
from .edit_place import GOUTTIERE, borne
from .edit_plan import trouve
from .reperes import T

CURSEURS = {"regle": "MOVE_X", "coin": "SCROLL_XY", "port": "CROSSHAIR", "edit": "HAND", "zone": "HAND", "note": "HAND", "carte": "HAND", "clip": "HAND"}
BORD_OEIL = GOUTTIERE - 40                              # dans l'en-tête d'une piste, l'œil est après, le cadenas juste avant
_clic = {"t": 0.0, "x": 0, "y": 0}


def pos(context, event):
    """La souris en points, y vers le bas"""
    r = next(q for q in context.area.regions if q.type == "WINDOW")
    return (event.mouse_x - r.x) / M.u(), (r.height - (event.mouse_y - r.y)) / M.u()


def defile(dx, dy):
    """Promène le regard, en points"""
    v = M.vue
    if v.ouvert:
        L = M.place(er.mesure(), v.ouvert)
        v.t0, v.sy = max(0, v.t0 + dx / v.pps), borne(v.sy + dy, 0, max(0, L.bas + v.sy + 30 - v.H))
    else:
        v.x, v.y = v.x + dx / v.k, v.y + dy / v.k
    M.redessine()


def curseur(q, outil):
    if outil != "V":
        return {"H": "HAND", "C": "KNIFE"}.get(outil, "DEFAULT" if M.vue.ouvert else "CROSSHAIR")
    if q[0] == "clip" and q[3]:
        return "MOVE_X"
    return "DEFAULT" if q[0] == "edit" and M.vue.ouvert else CURSEURS.get(q[0], "DEFAULT")


class _Ici:
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return M.ici(context.area) and context.region is not None and context.region.type == "WINDOW"


class AK_OT_edit_survol(_Ici, bpy.types.Operator):
    "Ce qui est sous la souris s'éclaire"
    bl_idname = "nemo_kit.edit_survol"
    bl_label = "Survol du bac à sable"

    def invoke(self, context, event):
        M.E["souris"] = pos(context, event)
        if M.E["geste"] is None and not M.vue.vise:
            panneau = N.survole(*pos(context, event))
            q = ("vide",) if panneau else S.sous(er.mesure(), *pos(context, event))
            c, dit = "DEFAULT" if panneau else None, M.E["conseil"]
            if O.grand() and not panneau:
                c = O.survol(q, *pos(context, event), event)
            if q != M.E["survol"] or dit != M.E["conseil"]:
                M.E["survol"] = q
                context.area.tag_redraw()
            context.window.cursor_set(c or curseur(q, M.E["outil"]))
        return {"PASS_THROUGH"}


class AK_OT_edit_roue(_Ici, bpy.types.Operator):
    "La molette grossit ; deux doigts sur un pavé promènent"
    bl_idname = "nemo_kit.edit_roue"
    bl_label = "Zoom du bac à sable"

    def invoke(self, context, event):
        x, y = pos(context, event)
        if N.sous(x, y):
            N.defile((event.mouse_y - event.mouse_prev_y) / M.u() if event.type.startswith("TRACKPAD") else -N.LIGNE if event.type == "WHEELUPMOUSE" else N.LIGNE, x)
        elif event.type == "TRACKPADPAN" and not (event.ctrl or event.oskey):
            defile((event.mouse_prev_x - event.mouse_x) / M.u(), (event.mouse_y - event.mouse_prev_y) / M.u())
        elif event.type in {"TRACKPADZOOM", "TRACKPADPAN"}:
            M.zoome(context, math.exp(borne((event.mouse_x - event.mouse_prev_x if event.type == "TRACKPADZOOM" else event.mouse_y - event.mouse_prev_y) * .01, -.4, .4)), x, y)
        elif event.shift:
            defile(-60 if event.type == "WHEELUPMOUSE" else 60, 0)
        else:
            M.zoome(context, 1.18 if event.type == "WHEELUPMOUSE" else 1 / 1.18, x, y)
        return {"FINISHED"}


# ---------------------------------------------------------------- un geste
def _choisit(cle, plus):
    if plus:
        M.sel.remove(cle) if cle in M.sel else M.sel.append(cle)
    elif cle not in M.sel:
        M.sel[:] = [cle]


def commence(context, x, y, event):
    """Bouton enfoncé → le geste, ou None si tout est déjà fait"""
    E, v, p = M.E, M.vue, er.mesure()
    b = {"x0": x, "y0": y, "x": x, "y": y, "bouge": False}
    if event.type == "MIDDLEMOUSE" or E["outil"] == "H":
        return {**b, "k": "main", "de": (x, y)}
    E["trou"] = None
    q, X, Y = S.sous(p, x, y), *v.plan(x, y)
    if not v.ouvert and E["outil"] in "ZMN":
        o, E["outil"] = E["outil"], "V"
        if o == "Z":
            return {**b, "k": "zone"}
        if o == "M":
            F.montage(X, Y)
            F.fini("Nouveau montage")
        else:
            i = F.note(X, Y)
            F.fini("Note")
            bpy.ops.nemo_kit.edit_nomme("INVOKE_DEFAULT", quoi=i)
        return None
    if O.grand():
        g = O.prend(context, q, b, event)
        if g is not O.PASSE:
            return g
    c = M.montage(q[1]).clip(q[2]) if q[0] == "clip" else None
    if c and POSE not in c.k and O.fixe(q[1], c):
        return F.dis(O.fixe(q[1], c))
    if E["outil"] == "C" and q[0] == "clip":
        m, L = M.montage(q[1]), M.place(p, q[1])
        F.couper(q[1], q[2], S.aimante(q[1], L, m, L.t(x), 0, m.clip(q[2]), True, False))
        E["trait"] = None
        return None
    return _prend(context, p, q, b, event)


def _prend(context, p, q, b, event):
    """Avec l'outil de sélection"""
    genre, i = q[0], q[1] if len(q) > 1 else None
    if genre == "agr":
        M.entre(context, i)
    elif genre == "piste":
        if b["x"] > BORD_OEIL:
            F.eteint(i, q[2])
        elif b["x"] > BORD_OEIL - 26:
            F.verrouille(i, q[2])
    elif genre == "plus":
        if i[0] == "e":
            F.piste(i, q[2])
    elif genre == "regle":
        M.montre(context, i, M.place(p, i).t(b["x"]))
        return {**b, "k": "tete", "m": i}
    elif genre == "port":
        return {**b, "k": "lien", "de": i}
    elif genre == "clip":
        return _prend_plan(context, p, q, b, event)
    elif genre in {"coin", "edit", "zone", "note", "carte"} and not (M.vue.ouvert and genre == "edit"):
        return _prend_element(context, p, genre, i, b, event)
    elif genre == "lien":
        _choisit((i,), event.shift)
        _montre_fleche(context, p, trouve(p.d, i))
    else:
        if not event.shift:
            M.sel.clear()
        if not M.vue.ouvert:
            return {**b, "k": "cadre"}
    return None


def _montre_fleche(context, p, l):
    """La vue va au milieu de cette transition, dans le film"""
    z = p.zone_du_lien(l)
    if z and z["compo"] and M.scene_de(z["id"]):
        s = next((s for s in p.film(z)[0] if s[3] is l), None)
        if s:
            M.montre(context, z["id"], s[1] + s[4] / 2)


def _prend_plan(context, p, q, b, event):
    _n, i, cle, bord = q
    c, L = M.montage(i).clip(cle), M.place(p, i)
    if POSE in c.k:                                     # un montage posé par les flèches : on choisit sa flèche, ou lui
        v = S._du_film(p, i, c)
        M.sel[:] = [(v["lien"],)] if v else [("clip", i, cle)]
        return None
    _choisit(("clip", i, cle), event.shift)
    s = M.montre(context, i)
    if c.x.name in s.objects if isinstance(c.x, bpy.types.Object) else True:
        T().pick(bpy.context, [k.k for j, k in M.clips_choisis() if j == i] or [c.k])
    if bord:
        return {**b, "k": "bord", "m": i, "cle": cle, "bord": bord, "c": c}
    long = c.d
    return {**b, "k": "clip", "m": i, "cle": cle, "cles": {cle}, "son": c.son, "dur": long, "prise": L.t(b["x"]) - c.s, "sauf": cle, "nom": c.nom, "media": c.de, "c": c}


def _prend_element(context, p, genre, i, b, event):
    o = trouve(p.d, i)
    _choisit((i,), event.shift)
    if genre == "coin":
        return {**b, "k": "coin", "o": o, "w": o["w"], "h": o["h"]}
    if len(M.sel) == 1 and genre == "edit" or genre == "zone" and o["compo"] and M.scene_de(i):
        M.montre(context, i)
    L = {q["id"]: q for q in F.choisis(p)}
    for z in [z for k, z in L.items() if k[0] == "z"]:
        L.update({q["id"]: q for q in p.contenu(z)})
    g = {**b, "k": "bloc", "o": o, "L": [(q, q["x"], q["y"]) for q in L.values()]}
    if genre == "carte" and len(M.sel) == 1:
        x = er.cible(i)
        if er.genre(x) != "SCENE":
            g.update(k="carte", media=x, son=er.genre(x) == "SOUND", dur=er.duree(x), nom=er.nom(x), prise=0)
    return g


def suit(context, g, x, y, event):
    """La souris avance"""
    dx, dy = x - g["x0"], y - g["y0"]
    g["x"], g["y"] = M.E["souris"] = x, y
    if not g["bouge"]:
        if math.hypot(dx, dy) < 4 and g["k"] not in {"main", "tete"}:
            return
        g["bouge"] = True
        if g["k"] == "bord":
            _rogne_commence(g)
    g["pousse"] = event.ctrl or event.oskey
    if O.suit(context, g, x, y):
        return
    {"main": _main, "tete": _tete, "clip": _clip, "bord": _bord, "coin": _coin, "bloc": _bloc, "carte": _bloc}.get(g["k"], lambda *_a: None)(context, g, x, y, dx, dy)


def _main(_c, g, x, y, *_a):
    defile(g["de"][0] - x, g["de"][1] - y)
    g["de"] = x, y


def _tete(context, g, x, *_a):
    m = M.montage(g["m"])
    M.montre(context, g["m"], borne(M.place(er.mesure(), g["m"]).t(x), 0, max(0, m.duree - 1 / m.ips)))


def _clip(_c, g, x, y, *_a):
    g["vers"] = S.vise(er.mesure(), x, y, g)
    g["volante"] = isinstance(g["media"], (bpy.types.Image, bpy.types.Scene)) and not M.vue.ouvert


def _rogne_commence(g):
    s = M.scene_de(g["m"])
    edit_fondu.denoue(s)
    m = ec.lis(s)
    c = m.clip(g["cle"])
    g.update(s=s, a=c.a, b=c.b, lim=ec.limites(s, m, c))


def _bord(context, g, x, *_a):
    s, i = g["s"], g["m"]
    m = ec.lis(s)
    c, L = m.clip(g["cle"]), M.place(er.mesure(), i)
    f = m.image(S.aimante(i, L, m, L.t(x), 0, c, True, False))
    a, b = (g["a"], borne(f - 1, g["a"], g["lim"][1])) if g["bord"] > 0 else (borne(f, g["lim"][0], g["b"]), g["b"])
    if (a, b) != (c.a, c.b):
        ec.borne(s, c, a, b)
        T().refresh_visibility(s)
        ec.sale(s)
        s.frame_set(b if g["bord"] > 0 else a)


def _coin(_c, g, _x, _y, dx, dy):
    g["o"]["w"], g["o"]["h"] = max(160, round(g["w"] + dx / M.vue.k)), max(90, round(g["h"] + dy / M.vue.k))


def _bloc(_c, g, x, y, dx, dy):
    p, k = er.mesure(), M.vue.k
    g["vers"] = S.vise(p, x, y, g) if g["k"] == "carte" else None
    o, ox, oy = next(q for q in g["L"] if q[0] is g["o"])
    X, Y, g["guides"] = ox + dx / k, oy + dy / k, ()
    if not g["vers"] and M.E["aimant"]:
        X, Y, g["guides"] = p.guides(o, X, Y, {q[0]["id"] for q in g["L"]}, 6 / k)
    for q, a, b in g["L"]:
        q["x"], q["y"] = round(a + X - ox), round(b + Y - oy)
    z = p.zone_de(o)
    g["zone"] = z["id"] if z else None


# ---------------------------------------------------------------- lâcher
def lache(context, g):
    E = M.E
    E["geste"] = E["trait"] = None
    if g["k"] == "lien":
        return _relie(g)
    if g["k"] in {"rogne", "groupe", "son"}:
        return O.lache(g)
    if not g["bouge"]:
        return None
    k, p = g["k"], er.mesure()
    x, y = min(g["x0"], g["x"]), min(g["y0"], g["y"])
    X, Y = M.vue.plan(x, y)
    w, h = abs(g["x"] - g["x0"]) / M.vue.k, abs(g["y"] - g["y0"]) / M.vue.k
    if k == "cadre" and M.vue.ouvert:
        O.encadre(g)
    elif k == "cadre":
        for o in [*p.d["edits"], *p.d["cartes"], *p.d["notes"]]:
            a, b, c, d = p.rect(o)
            if a < X + w and a + c > X and b < Y + h and b + d > Y and (o["id"],) not in M.sel:
                M.sel.append((o["id"],))
    elif k == "zone":
        F.zone(X, Y, w, h)
        F.fini("Tracer une zone")
    elif k == "bord":
        ec.accorde(g["s"])
        edit_fondu.renoue(bpy.context, g["s"])
        ec.accorde(g["s"])
        F.fini("Rogner")
    elif k == "clip":
        _pose_plan(g)
    elif k == "carte" and g.get("vers"):
        _remet(g)
        if F.poser(g["media"], g["vers"], g["pousse"]):
            F.fini("Poser dans un montage")
            if E["piocher"] == g["vers"]["m"]:
                M.entre(context, E["piocher"])
    elif k in {"coin", "bloc", "carte"}:
        F.fini("Déplacer")
    return None


def _pose_plan(g):
    v = g.get("vers")
    if v:
        if F.deplacer(g["m"], g["cle"], v, g["pousse"]):
            F.fini("Déplacer un plan")
        return
    q = S.sous(er.mesure(), g["x"], g["y"])
    if M.vue.ouvert or q[0] not in {"vide", "zone"} or not isinstance(g["media"], (bpy.types.Image, bpy.types.Scene)):
        return
    X, Y = M.vue.plan(g["x"], g["y"])                    # sorti du montage : il redevient un élément du plan
    M.sel[:] = [("clip", g["m"], g["cle"])]
    x = g["media"]
    F.retirer()
    M.sel[:] = [(er.carte(x, X - 60, Y - 30)["id"],)]
    F.fini("Sortir d'un montage")


def _relie(g):
    """Une flèche va jusqu'à un montage ; dans le vide ou d'un simple clic, elle en crée un"""
    p = er.mesure()
    if g["bouge"]:
        q = S.sous(p, g["x"], g["y"])
        b = q[1] if len(q) > 1 and q[1][0] == "e" else None
        if b is None:
            if q[0] not in {"vide", "zone"}:
                return
            X, Y = M.vue.plan(g["x"], g["y"])
            b = F.montage(X, Y - 90)
    else:
        r = p.rect(trouve(p.d, g["de"]))
        b = F.montage(r[0] + r[2] + 110, r[1])
    l = er.mesure().relier(g["de"], b)
    if l:
        M.sel[:] = [(l["id"],)]
        F.fini("Relier")


def _remet(g):
    for q, a, b in g["L"]:
        q["x"], q["y"] = a, b


def renonce(g):
    """Échap : tout redevient comme avant"""
    M.E["geste"] = M.E["trait"] = None
    if g["k"] in {"rogne", "groupe", "son"}:
        O.renonce(g)
    elif g["k"] in {"bloc", "carte"}:
        _remet(g)
    elif g["k"] == "coin":
        g["o"]["w"], g["o"]["h"] = g["w"], g["h"]
    elif g["k"] == "bord" and g["bouge"]:
        ec.borne(g["s"], ec.lis(g["s"]).clip(g["cle"]), g["a"], g["b"])
        edit_fondu.renoue(bpy.context, g["s"])
        ec.accorde(g["s"])


def double(context, q, x, y):
    """Double-clic : ouvrir"""
    genre, i = q[0], q[1] if len(q) > 1 else None
    if genre in {"edit", "zone"} and not M.vue.ouvert:
        if genre == "edit" or trouve(er.lis(), i)["compo"]:
            M.entre(context, i)
        else:
            bpy.ops.nemo_kit.edit_nomme("INVOKE_DEFAULT", quoi=i)
    elif genre == "note":
        bpy.ops.nemo_kit.edit_nomme("INVOKE_DEFAULT", quoi=i)
    elif genre in {"clip", "carte"}:
        M.ouvre_media(context, M.montage(i).clip(q[2]).de if genre == "clip" else er.cible(i))
    elif genre == "vide":
        bpy.ops.wm.call_menu(name="AK_MT_edit_vide")


class AK_OT_edit_souris(_Ici, bpy.types.Operator):
    "Choisir, tirer, rogner, relier"
    bl_idname = "nemo_kit.edit_souris"
    bl_label = "Souris du bac à sable"

    def invoke(self, context, event):
        if M.vue.vise:
            return {"FINISHED"}
        x, y = pos(context, event)
        if N.sous(x, y):
            return bpy.ops.nemo_kit.edit_sons_souris("INVOKE_DEFAULT") if event.type == "LEFTMOUSE" else {"FINISHED"}
        M.E["clic"] = x, y
        t = time.monotonic()
        deux = event.type == "LEFTMOUSE" and (event.value == "DOUBLE_CLICK" or t - _clic["t"] < context.preferences.inputs.mouse_double_click_time / 1000 and math.hypot(x - _clic["x"], y - _clic["y"]) < 8)
        _clic.update(t=0.0 if deux else t, x=x, y=y)
        if deux:
            double(context, S.sous(er.mesure(), x, y), x, y)
            return {"FINISHED"}
        g = commence(context, x, y, event)
        M.redessine()
        if g is None:
            return {"FINISHED"}
        self.bouton, M.E["geste"] = event.type, g
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        g = M.E["geste"]
        if g is None or not M.ici(context.area):
            return {"CANCELLED"}
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            renonce(g)
        elif event.type == self.bouton and event.value == "RELEASE":
            lache(context, g)
        elif event.type in {"MOUSEMOVE", "LEFT_CTRL", "RIGHT_CTRL", "OSKEY"}:
            suit(context, g, *pos(context, event), event)
            M.redessine()
            return {"RUNNING_MODAL"}
        else:
            return {"RUNNING_MODAL"}
        M.redessine()
        return {"FINISHED"}


CLS = (AK_OT_edit_survol, AK_OT_edit_roue, AK_OT_edit_souris)


def register():
    for c in CLS:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLS):
        bpy.utils.unregister_class(c)
