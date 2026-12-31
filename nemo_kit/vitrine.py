"""Une vitrine : un volet qui montre des images, en vignettes ou en liste, avec leur nom, une étoile et des titres.
Blender n'a pas de bouton-image : le volet réserve la place, on dessine dedans et on répond nous-mêmes à la souris, comme dans le panneau Projet.
fx_vitrine.py s'en sert pour les effets, presets_vitrine.py pour les préréglages, brosses_vitrine.py pour les brosses."""
import math
import bpy
from . import peek, projet_vignettes as pics, reperes, vitrine_images as images, tire_calque
from .gfx import Pen, fit, text, width
from .project import room
from .style import ACCENT, DIM, FAINT, PANEL3, TEXT, rgb

TILE, NAME, GAP, TITLE, ROW = 74, 17, 6, 22, 27         # en points : la largeur souhaitée d'une vignette, son nom, l'écart, un titre, une ligne de la liste
WHITE, ROOT, HERE, OWN = "FFFFFF", "/", "@", "OWN"        # la racine ; ce qui commence par « @ » est livré avec le kit ; l'image que la vitrine dessine elle-même
ASPECT = (("VIGN", "Vignettes", "Une image chacun, qui bouge sous la souris", "IMGDISPLAY"), ("ANIM", "Vignettes animées", "Toutes les vignettes visibles bougent", "PLAY"),
          ("LISTE", "Liste", "Un par ligne, une petite image et son nom entier", "LONGDISPLAY"))
ALL = []                                                # toutes les vitrines du kit
over = {"region": 0, "what": "", "key": ""}             # ce qui est sous la souris
_place = {"rect": None}                                 # (fenêtre, x, y, x, y) du volet survolé, pour savoir quand la souris en sort


def layout(L, w, u, rows=False, tile=TILE, ratio=16 / 9, row=ROW, wide=16 / 9):
    """La place de chaque image, depuis le haut → ([(genre, clé, x, y, largeur, hauteur)], hauteur totale). rows : en liste, une par ligne ; ratio et wide : largeur sur hauteur d'une vignette, et en liste"""
    n = max(2, int((w + GAP * u) / ((tile + GAP) * u)))
    a = (w - (n - 1) * GAP * u) / n
    h, y, out = a / ratio, 0, []
    for title, K in L:
        if title:
            out.append(("TITLE", title, 0, y, w, TITLE * u))
            y += TITLE * u
        if rows:
            out += [("TILE", k, 0, y + i * row * u + 2 * u, (row - 4) * u * wide, (row - 4) * u) for i, k in enumerate(K)]
            y += (len(K) if title else max(1, len(K))) * row * u
            continue
        for i, k in enumerate(K):
            out.append(("TILE", k, i % n * (a + GAP * u), y + i // n * (h + NAME * u + GAP * .5 * u), a, h))
        y += (len(K) + n - 1) // n * (h + NAME * u + GAP * .5 * u) if K else 0 if title else 26 * u
    return out, y


class Vitrine:
    """À compléter : name, able, choice, image, blank, empty, title, click"""
    panel, head = "", 53                                # le volet, et la hauteur de ses boutons au-dessus des images, en points
    sizes = {}                                          # les mesures de layout, si ce ne sont pas celles d'une image 16/9
    etoiles = True                                      # ses vignettes se mettent en favoris

    def __init__(self):
        self.need, self.wide, self.zones = {}, {}, {}
        self.drag = {"key": "", "over": None}           # ce qu'on tire, et le dossier visé : "" pour la racine
        ALL.append(self)

    # ------------------------------------------------------------ ce que chacune dit d'elle
    def able(self, _key, _objs):
        return True

    def current(self, _key):
        """Celle dont on se sert en ce moment : elle reste entourée"""
        return False

    def hint(self, _key):
        """Un petit mot à droite, en liste"""
        return ""

    def title(self, key):
        """(texte, déplié ? None pour un titre simple, nombre)"""
        return key, None, None

    def paint_own(self, L, u):
        """Les vignettes que la vitrine dessine elle-même : [(clé, cadre, utilisable, survolée)]"""

    # ------------------------------------------------------------ prendre et glisser, pour celles qui se rangent
    def home(self, _key):
        """Le dossier d'une vignette, "" à la racine"""
        return ""

    def movable(self, _key):
        return False

    def posable(self, _key, _is_dir):
        """Se tire jusqu'à un calque ?"""
        return False

    def partout(self, _key):
        """Se pose aussi où il n'y a pas de calque : il apporte les siens"""
        return False

    def essai(self, _key):
        """L'effet que le mode Edit montre dans la vue avant qu'on lâche, ou « » quand il n'y en a pas"""
        return ""

    def tap(self, op, context, key, is_dir):
        """Un clic, au relâcher ; ou lâché sur un calque, qui vient d'être choisi"""

    def drop(self, op, key, is_dir, to):
        """Lâché sur ce dossier"""

    def hold(self, key, is_dir):
        bpy.ops.nemo_kit.vitrine_hold("INVOKE_DEFAULT", which=ALL.index(self), key=key, is_dir=is_dir)
        return {"CANCELLED"}                            # l'annuler est celui de ce que fait le clic

    def aim(self):
        """Le titre visé par ce qu'on tire"""
        return None if self.drag["over"] is None else self.drag["over"] or ROOT

    def aimed(self, event, key, is_dir):
        """Le dossier sous la souris, None si ce qu'on tire ne peut pas y aller"""
        x, y, r = event.mouse_region_x, event.mouse_region_y, bpy.context.region
        for x0, y0, x1, y1, g, k in reversed(self.zones.get(r.as_pointer(), ()) if r else ()):
            if x0 <= x < x1 and y0 <= y < y1:
                to = ("" if k == ROOT else k) if g == "TITLE" else self.home(k)
                bad = to[:1] == HERE or to == self.home(key) or is_dir and (to + "/").startswith(key + "/")
                return None if bad else to
        return None

    # ------------------------------------------------------------ le volet
    def reserve(self, l, context, L):
        """Garde la place des images dans le volet"""
        k, u = context.region.as_pointer(), context.preferences.system.ui_scale
        P, h = layout(L, self.wide.get(k, context.region.width - 46 * u), u, self.choice()["aspect"] == "LISTE", **self.sizes)
        self.need[k] = P
        room(l, h)

    def paint(self, r):
        k = r.as_pointer()
        self.zones[k] = []
        q = peek.panel(r, self.panel) if k in self.need else None
        if q is None or q[6]:
            return
        u = bpy.context.preferences.system.ui_scale
        x0, w, top = q[1] + 9 * u, q[3] - q[1] - 18 * u, q[5] - self.head * u
        if abs(self.wide.get(k, 0) - w) > 1:
            self.wide[k] = w
            redraw(.01)
        tiles, words, titles = [], [], []
        for genre, key, x, y, tw, th in self.need[k]:
            x, y1 = x0 + x, top - y
            if y1 < 0 or y1 - th - NAME * u > r.height: # hors de l'écran
                continue
            (titles if genre == "TITLE" else tiles).append((key, x, y1 - th, x + tw, y1))
        if not self.need[k]:
            words.append((x0 + 2 * u, top - 16 * u, self.empty(), 10 * u, rgb(FAINT)))
        self._titles(k, titles, words, u)
        self._tiles(k, tiles, words, x0, w, u)

    def _titles(self, k, L, words, u):
        p = Pen()
        for key, x, y, x1, y1 in L:
            name, opened, n = self.title(key)
            on = over["region"] == k and (over["what"], over["key"]) == ("TITLE", key)
            if opened is None:
                words.append((x, y1 - 15 * u, name, 10 * u, rgb(DIM)))
                continue
            aimed = self.aim() == key
            if on or aimed:
                p.rect(x - 2 * u, y + 1 * u, x1 + 2 * u, y1 - 1 * u, rgb(ACCENT if aimed else PANEL3, .55 if aimed else 1), 4 * u)
            c, a, b = rgb(TEXT if on or aimed else DIM), x + 5 * u, (y + y1) / 2
            p.line([(a - 3 * u, b + 1.6 * u), (a, b - 1.6 * u), (a + 3 * u, b + 1.6 * u)] if opened else [(a - 1.6 * u, b + 3 * u), (a + 1.6 * u, b), (a - 1.6 * u, b - 3 * u)], c, 1.3 * u)
            words.append((x + 14 * u, b - 3.7 * u, fit(name, 10.5 * u, x1 - x - 44 * u), 10.5 * u, c))
            if n is not None:
                words.append((x1 - 5 * u - width(str(n), 9.5 * u), b - 3.4 * u, str(n), 9.5 * u, rgb(FAINT)))
            self.zones[k].append((x, y, x1, y1, "TITLE", key))
        p.flush()

    def _tiles(self, k, tiles, words, x0, w, u):
        """Les vignettes, leur nom, l'étoile, et celle qui est sous la souris"""
        p, d, objs = Pen(), self.choice(), self.layers()
        rows, all_move, s = d["aspect"] == "LISTE", d["aspect"] == "ANIM", 9.5 * u
        sheets, top, full, own = {}, [], None, []
        for key, x, y, x1, y1 in tiles:
            ok, on, box, name = self.able(key, objs), over["region"] == k and over["key"] == key and over["what"] != "TITLE", (x, y, x1, y1), self.name(key)
            now = self.current(key)
            c = rgb(TEXT if on or now else DIM if ok else FAINT)
            if rows and (on or now):
                p.rect(x0 - 2 * u, y - 2 * u, x0 + w + 2 * u, y1 + 2 * u, rgb(ACCENT, .38) if now else rgb(PANEL3), 4 * u)
            p.rect(*box, rgb(PANEL3), 5 * u)
            pic = self.image(key, on or all_move)
            if pic is OWN:
                own.append((key, box, ok, on))
            elif pic:
                sheets.setdefault((pic[0], ok), []).append((pic[1], *box))
            else:
                self.blank(p, words, key, (x + x1) / 2, (y + y1) / 2, u * (.6 if rows else 1), rgb(TEXT if ok else FAINT, .75))
            if rows:
                more, room_ = self.hint(key), x0 + w - 24 * u - x1 - 8 * u
                if more and width(more, 9 * u) < room_ * .4:
                    words.append((x0 + w - 22 * u - width(more, 9 * u), (y + y1) / 2 - 3.2 * u, more, 9 * u, rgb(FAINT)))
                    room_ -= width(more, 9 * u) + 8 * u
                words.append((x1 + 8 * u, (y + y1) / 2 - 3.5 * u, fit(name, 10.5 * u, room_), 10.5 * u, c))
                area, at = (x0, y - 2 * u, x0 + w, y1 + 2 * u), (x0 + w - 9 * u, (y + y1) / 2)
            else:
                words.append((x + 1.5 * u, y - 11 * u, name if width(name, s) <= x1 - x - 2 * u else fit(name, s, x1 - x - 2 * u), s, c))
                if on and width(name, s) > x1 - x - 2 * u:      # nom coupé : en entier sous la souris
                    full = (max(x0, min(x + 1.5 * u, x0 + w - width(name, s) - 3 * u)), y - 11 * u, name, s, rgb(TEXT))
                area, at = (x, y - NAME * u, x1, y1), (x1 - 9 * u, y1 - 9 * u)
            self.zones[k].append((*area, "TILE", key))
            if key in d["fav"] or on and self.etoiles:
                top.append(("*", *at, key in d["fav"], on))
                self.zones[k].append((at[0] - 10 * u, at[1] - 10 * u, at[0] + 10 * u, at[1] + 10 * u, "STAR", key))
            if (on or now) and not rows:
                top.append(("O", *box))
        p.flush()
        for (tex, ok), boxes in sheets.items():
            images.draw(tex, boxes, 5 * u, 1.0 if ok else .3)
        self.paint_own(own, u)
        _over_all(words, top, full, u)
        if sheets and (all_move or any(q[0] == "O" or rows and q[4] for q in top)):
            play()


def _over_all(words, top, full, u):
    """Par-dessus les images : le cadre de la vignette survolée, les étoiles, les noms"""
    p = Pen()
    for q in top:
        if q[0] == "O":
            p.rect(*q[1:], (0, 0, 0, 0), 5 * u, rgb(ACCENT), 1.8 * u)
    stars(p, [q for q in top if q[0] == "*"], u)
    p.flush()
    for q in words:
        text(*q)
    if full:
        p = Pen()
        p.rect(full[0] - 3 * u, full[1] - 4 * u, full[0] + width(*full[2:4]) + 3 * u, full[1] + 9 * u, rgb(PANEL3), 3 * u)
        p.flush()
        text(*full)


def stars(p, L, u):
    """L'étoile des favoris : pleine quand il en est un"""
    for _k, x, y, full, on in L:
        p.dot(x, y, 7.5 * u, rgb("0B0A0D", .62))
        P = [(x + math.sin(i * math.pi / 5) * (4.6 if i % 2 == 0 else 2) * u, y + math.cos(i * math.pi / 5) * (4.6 if i % 2 == 0 else 2) * u) for i in range(10)]
        c = rgb("F5C24B" if full else WHITE, 1 if full or on else .7)
        if full:
            for i in range(10):
                p.tri((x, y), P[(i + 1) % 10], P[i], c)
        p.line(P, c, 1 * u, True)


def _next():
    if pics._busy():
        return .5
    redraw()
    return None


def play():
    """Encore une image dans un douzième de seconde, sauf pendant un geste, une lecture ou un rendu"""
    if not bpy.app.timers.is_registered(_next):
        bpy.app.timers.register(_next, first_interval=1 / images.FPS, persistent=True)      # sans quoi ouvrir un fichier l'arrête


def redraw(wait=0.0):
    def f():
        for a in reperes.partout(bpy.context):
            if a.type == "NLA_EDITOR":
                a.tag_redraw()
    bpy.app.timers.register(f, first_interval=wait) if wait else f()


# ---------------------------------------------------------------- la souris
def hit(context, event):
    """(vitrine, genre, clé) sous la souris"""
    r = context.region
    if r is not None and r.type == "UI" and context.area.type == "NLA_EDITOR":
        x, y = event.mouse_region_x, event.mouse_region_y
        for v in ALL:
            q = next(((g, k) for x0, y0, x1, y1, g, k in reversed(v.zones.get(r.as_pointer(), ())) if x0 <= x < x1 and y0 <= y < y1), None)
            if q:
                return v, *q
    return None, "", ""


class AK_OT_vitrine_hover(bpy.types.Operator):
    "Éclaire la vignette sous la souris"
    bl_idname = "nemo_kit.vitrine_hover"
    bl_label = "Survol des vignettes"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        (_v, what, key), r = hit(context, event), context.region
        now = {"region": r.as_pointer() if what else 0, "what": what, "key": key}
        if now != over:
            over.update(now)
            _place["rect"] = (context.window.as_pointer(), r.x, r.y, r.x + r.width, r.y + r.height) if what else None
            redraw()
        return {"PASS_THROUGH"}


class AK_OT_vitrine_leave(bpy.types.Operator):
    "Éteint la vignette quand la souris s'en va"
    bl_idname = "nemo_kit.vitrine_leave"
    bl_label = "Sortie des vignettes"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return _place["rect"] is not None

    def invoke(self, context, event):
        w, x0, y0, x1, y1 = _place["rect"]
        if context.window.as_pointer() != w or not (x0 <= event.mouse_x < x1 and y0 <= event.mouse_y < y1):
            _place["rect"] = None
            over.update(region=0, what="", key="")
            redraw()
        return {"PASS_THROUGH"}


class AK_OT_vitrine_click(bpy.types.Operator):
    "Un clic se sert de la vignette ; un clic sur l'étoile la range dans les favoris"
    bl_idname = "nemo_kit.vitrine_click"
    bl_label = "Cliquer une vignette"
    bl_options = {"UNDO", "INTERNAL"}
    menu: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        v, what, key = hit(context, event)
        return v.click(self, context, what, key, self.menu) if v else {"PASS_THROUGH"}


class AK_OT_vitrine_hold(bpy.types.Operator):
    "Clic : s'en servir. Glisser sur un calque : le lui donner. Glisser sur un dossier : ranger"
    bl_idname = "nemo_kit.vitrine_hold"
    bl_label = "Tenir une vignette"
    bl_options = {"INTERNAL"}
    which: bpy.props.IntProperty()
    key: bpy.props.StringProperty()
    is_dir: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.x, self.y, self.moved = event.mouse_x, event.mouse_y, False
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        v = ALL[self.which]
        if event.type == "MOUSEMOVE":
            if not self.moved and (v.movable(self.key) or v.posable(self.key, self.is_dir)) and max(abs(event.mouse_x - self.x), abs(event.mouse_y - self.y)) > 4 * context.preferences.system.ui_scale:
                self.moved = True
                context.window.cursor_modal_set("HAND")
                tire_calque.commence()
            if self.moved:
                v.drag.update(key=self.key, over=v.aimed(event, self.key, self.is_dir) if v.movable(self.key) else None)
                if v.posable(self.key, self.is_dir):
                    tire_calque.suit(context, event, v.name(self.key), v.partout(self.key), v.essai(self.key))
                redraw()
            return {"RUNNING_MODAL"}
        give_up = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not give_up and (event.type != "LEFTMOUSE" or event.value != "RELEASE"):
            return {"RUNNING_MODAL"}
        to = v.drag["over"]
        self.cancel(context)
        if give_up:
            return {"CANCELLED"}
        if self.moved and to is not None:
            v.drop(self, self.key, self.is_dir, to)
        elif not self.moved or v.posable(self.key, self.is_dir) and tire_calque.choisit(context, event, v.partout(self.key)):
            v.tap(self, context, self.key, self.is_dir)
        redraw()
        return {"FINISHED"}

    def cancel(self, context):
        ALL[self.which].drag.update(key="", over=None)
        if self.moved:
            tire_calque.finit()
            context.workspace.status_text_set(None)
            context.window.cursor_modal_restore()
        redraw()


classes, _keys, _handle = (AK_OT_vitrine_hover, AK_OT_vitrine_leave, AK_OT_vitrine_click, AK_OT_vitrine_hold), [], None


def _paint():
    r, a = bpy.context.region, bpy.context.area
    for v in ALL if a is not None and r is not None else ():
        v.paint(r)


def register():
    global _handle
    images.told[0] = redraw
    for c in classes:
        bpy.utils.register_class(c)
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    _handle = bpy.types.SpaceNLA.draw_handler_add(_paint, (), "UI", "POST_PIXEL")
    km = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
    for button in ("LEFTMOUSE", "RIGHTMOUSE"):
        i = km.keymap_items.new("nemo_kit.vitrine_click", button, "PRESS")
        i.properties.menu = button == "RIGHTMOUSE"
        _keys.append((km, i))
    _keys.append((km, km.keymap_items.new("nemo_kit.vitrine_hover", "MOUSEMOVE", "ANY", any=True)))
    km = kc.keymaps.new(name="Window", space_type="EMPTY")
    _keys.append((km, km.keymap_items.new("nemo_kit.vitrine_leave", "MOUSEMOVE", "ANY", any=True)))


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceNLA.draw_handler_remove(_handle, "UI")
        _handle = None
    if bpy.app.timers.is_registered(_next):
        bpy.app.timers.unregister(_next)
    images.forget()
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
