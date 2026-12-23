"""La bulle de la liste : la souris s'arrête sur une icône, et ce qu'elle cache s'ouvre à côté de la ligne, sans la couvrir. Un clic sur un nom choisit ce calque.
Elle s'en va dès qu'on clique ailleurs, qu'on tire, qu'on fait défiler ou qu'on lit la compo. Ce qu'elle montre vient de « reads » : parents_bulle.py, caches_bulle.py"""
from collections import namedtuple
from functools import partial
from types import SimpleNamespace
import bpy
from . import folders, liste_survol, precomp, tl_colonnes, tl_survol, units
from .gfx import Pen, fit, text, width
from .style import ACCENT, ACCENT_HI, DIM, FAINT, KEY, PANEL3, TEXT, rgb
from .units import T

DELAY, LINE, HEAD, PAD, WIDE = .35, 19, 17, 6, 250      # secondes ; hauteur d'une ligne, du titre, marge et plus grande largeur, en points
Line = namedtuple("Line", "to name right more lead up", defaults=("", "", False, False))      # calque ou dossier à choisir, ou None, son nom, à droite, à côté du nom, passe avant les autres ?, au-dessus des autres ?
reads = {}                                              # {case survolée (liste_survol) : f(contexte, calque ou contrôle, calque ou dossier) → (titre, [Line])}
opened = None                                           # la bulle ouverte : la ligne et l'icône, la zone, et où sont ses noms
_wait = None                                            # (ligne, icône) où la souris attend


def _folder(o):
    """Le dossier que montre une ligne de la bulle, ou None si c'est un calque"""
    return o if isinstance(o, bpy.types.Collection) else precomp.folder_any(o) if precomp.is_ctl(o) else None


def _find(context, region, uid):
    """(calque ou contrôle, bas, haut, calque ou dossier) de cette ligne, ou None si elle n'est plus là"""
    rows, subs, *_ = T().rows(context, region)
    q = next(((o, a, b, o) for _i, o, a, b in rows if o.session_uid == uid), None)
    return q or next(((precomp.ctl(c), a, b, c) for c, p, a, b, _d in subs if p == T().ROW_FOLDER and c.session_uid == uid), None)


def _busy(context):
    return units.gesture() or context.screen.is_animation_playing


@bpy.app.handlers.persistent
def _plays(*_):
    """La lecture ne redessine pas forcément la liste : c'est elle qui prévient"""
    close()


def close():
    global opened, _wait
    was, opened, _wait = opened, None, None
    if was:
        T().redraw()


# ---------------------------------------------------------------- ouvrir, garder, fermer
def rest(context, x):
    """La souris s'est posée quelque part dans la liste : sur une icône qui a quelque chose à montrer, la bulle s'ouvre dans un instant"""
    global _wait
    s = tl_survol.spot
    key = (x.session_uid, s[0]) if x is not None and s and s[0] in reads else None
    if key is None:
        _wait = None
    elif key != _wait and not (opened and opened.key == key):
        _wait = key
        bpy.app.timers.register(partial(_open, key, s[1:], context.window, context.area.as_pointer()), first_interval=DELAY)


def _read(context, key, q):
    """(titre, lignes) de la bulle de cette icône ; q : ce que rend _find"""
    return reads[key[1]](context, q[0], q[3]) if q and q[0] and key[1] in reads else ("", [])


def _open(key, icon, window, area):
    global opened, _wait
    if key != _wait or window not in list(bpy.context.window_manager.windows):
        return
    _wait = None
    a = next((a for a in window.screen.areas if a.as_pointer() == area and a.type == "DOPESHEET_EDITOR"), None)
    r = a and next((r for r in a.regions if r.type == "CHANNELS"), None)
    if r:
        with bpy.context.temp_override(window=window, area=a, region=r):
            if not _busy(bpy.context) and _read(bpy.context, key, _find(bpy.context, r, key[0]))[1]:
                opened = SimpleNamespace(key=key, icon=icon, slots=tl_colonnes.slots(r), area=area, scene=bpy.context.scene.name, at=bpy.context.scene.ak_defile, rect=None, spots=[], over=None)
                r.tag_redraw()


def hold(context, event):
    """La souris bouge pendant que la bulle est là. Rend vrai si elle est dedans : la liste, dessous, ne s'allume pas"""
    if not opened:
        return False
    if event is None or not opened.rect or context.area.as_pointer() != opened.area:
        if event is None or opened.rect:
            close()
        return False
    mx, my, u, (x0, y0, x1, y1) = event.mouse_region_x, event.mouse_region_y, T().px, opened.rect
    if x0 - u(3) <= mx <= x1 + u(3) and y0 - u(3) <= my <= y1 + u(3):
        now = next((n for n, (_p, a, b) in enumerate(opened.spots) if a <= my < b), None)
        if now != opened.over:
            opened.over = now
            context.region.tag_redraw()
        return True
    q = _find(context, context.region, opened.key[0])
    if not q or not (q[1] - u(4) <= my <= q[2] + u(4) and opened.icon[0] - u(2) <= mx <= opened.icon[1] + u(2)):
        close()
    elif opened.over is not None:
        opened.over = None
        context.region.tag_redraw()
    return False


def press(context, event):
    """Un clic : sur un nom, il choisit ce calque ; ailleurs, la bulle s'efface et le clic fait son travail"""
    b = opened
    close()
    if not b or not b.rect or context.area.as_pointer() != b.area:
        return None
    mx, my, (x0, y0, x1, y1) = event.mouse_region_x, event.mouse_region_y, b.rect
    if not (x0 <= mx <= x1 and y0 <= my <= y1):
        return None
    p = next((p for p, a, z in b.spots if a <= my < z), None)
    if p is None or not choose(context, p):
        return {"CANCELLED"}
    return {"FINISHED"}


def locked(p):
    c = _folder(p)
    return c.ak_lock if c else p.hide_select


def choose(context, p):
    """Choisit ce calque, déplie les dossiers qui le cachent et le fait venir dans la partie visible de la liste"""
    t, r, c = T(), context.region, _folder(p)
    if locked(p) or (c not in context.scene.collection.children_recursive if c else p.name not in context.view_layer.objects):
        return False
    for d in precomp.homes(context.scene).get(c or p, ()):
        if not d.ak_ouvert:
            d.ak_ouvert = True
    folders.focus(context, c) if c else t.pick(context, [p])
    q = _find(context, r, (c or p).session_uid)
    if q:
        low, high = t.foot(r)[1], t.marker_band(r)[0]
        d = q[2] - high if q[2] > high else q[1] - low if q[1] < low else 0
        if d:
            t.scroll(context, r, context.scene.ak_defile - d)
    t.redraw()
    return True


# ---------------------------------------------------------------- dessin
def place(L, y0, y1, n, head=0):
    """(bas de la bulle, nombre de lignes), head : hauteur du titre. La bulle va sous la ligne si elle y tient, sinon au-dessus, sinon du côté le plus grand avec ce qui tient"""
    u = L.u
    low, high, tall = L.t.foot(L.ctx.region)[1] + u(2), L.t.marker_band(L.ctx.region)[0] - u(2), lambda n: u(LINE) * n + 2 * u(PAD) + head
    down, up = y0 - u(2) - low, high - y1 - u(2)
    if tall(n) > max(down, up):
        n = max(0, (max(down, up) - 2 * u(PAD) - head) // u(LINE))
    return (y0 - u(2) - tall(n) if tall(n) <= down else y1 + u(2)), n


def shorten(todo, n):
    """Ce qui tient en n lignes : ce qui est au-dessus part d'abord, et celui qui passe avant les autres reste toujours"""
    if len(todo) <= n:
        return todo
    L = [q for q in todo if not q.up]
    if len(L) <= n:
        return L
    L.sort(key=lambda q: not q.lead)
    return L[:1] if n == 1 else L[:n - 1] + [Line(None, f"et {len(L) - n + 1} autres", up=True)]


def fits(L, y0, y1, todo):
    """(lignes, bas, hauteur du titre) de ce qui tient à côté de la ligne. Le titre s'efface s'il prend la place d'un nom"""
    head, need = L.u(HEAD), sum(not q.up for q in todo)
    if place(L, y0, y1, len(todo), head)[1] < need:
        head = 0
    n = place(L, y0, y1, len(todo), head)[1]
    todo = shorten(todo, n) if n else []
    return todo, place(L, y0, y1, len(todo), head)[0], head


def draw(L):
    b = opened
    if not b or L.ctx.area.as_pointer() != b.area:
        return
    q = _find(L.ctx, L.ctx.region, b.key[0])
    if not q or b.slots != L.c["slots"] or b.scene != L.sc.name or b.at != L.sc.ak_defile or _busy(L.ctx):
        return close()
    title, todo = _read(L.ctx, b.key, q)
    todo, y, head = fits(L, q[1], q[2], todo)
    if not todo:
        return close()
    u, s = L.u, L.u(11)
    right = max(width(q.right, u(10)) for q in todo)
    w = max(width(q.name, s) + (width(q.more, u(9)) + u(8) if q.more else 0) + (u(12) if q.up else 0) for q in todo) + right + u(46)
    w = round(min(max(w, u(120), width(title, u(9)) + u(24)), u(WIDE), L.w - u(8)))
    x = round(min(max(u(4), b.icon[0] - u(4)), L.w - u(4) - w))
    b.rect, b.spots = (x, y, x + w, y + u(LINE) * len(todo) + 2 * u(PAD) + head), []
    p, words = Pen(), []
    card(L, p, b.rect)
    if head:
        words.append((x + u(10), b.rect[3] - u(PAD) - u(11), fit(title, u(9), w - u(20)), u(9), rgb(DIM)))
    lines(L, p, words, b, todo, b.rect[3] - u(PAD) - head, right)
    p.flush()
    for q in words:
        text(*q)


def card(L, p, rect):
    """Le fond et son ombre"""
    u, (x0, y0, x1, y1) = L.u, rect
    for d, a in ((4, .10), (2, .16)):
        p.rect(x0 - u(d), y0 - u(d + 1), x1 + u(d), y1 + u(d - 1), (0, 0, 0, a), u(8))
    p.rect(x0, y0, x1, y1, rgb(PANEL3), u(6), rgb(FAINT, .8), 1)


def lines(L, p, words, b, todo, y1, right):
    """Les lignes, de haut en bas à partir de y1 ; right : place du texte de droite"""
    u, s, x, w, was = L.u, L.u(11), b.rect[0], b.rect[2] - b.rect[0], False
    for i, q in enumerate(todo):
        y0, dx = y1 - u(LINE), u(12) if q.up and q.to else 0
        cy, hue = (y0 + y1) / 2, rgb(TEXT) if q.lead else rgb(DIM)
        if q.up and not was and i:                      # un filet sépare ce qui est au-dessus
            p.rect(x + u(8), y1 - .5, x + w - u(8), y1 + .5, rgb(FAINT, .5))
        was = q.up
        if q.to:
            b.spots.append((q.to, y0, y1))
            if b.over == len(b.spots) - 1 and not locked(q.to):
                p.rect(x + u(3), y0 + 1, x + w - u(3), y1 - 1, rgb(ACCENT, .38), u(4))
                hue = rgb(TEXT)
            p.dot(x + u(14) + dx, cy, u(4), tint(L, q.to))
            if q.up:
                p.line([(x + u(14), y1 - u(3)), (x + u(14), cy), (x + u(20), cy)], rgb(FAINT), u(1))
        if q.lead:
            p.rect(x + u(3), cy - u(6), x + u(5.5), cy + u(6), rgb(ACCENT_HI), u(1))
        name = fit(q.name, s, w - u(46) - right - dx - (width(q.more, u(9)) + u(8) if q.more else 0))
        words.append((x + u(24) + dx, cy - u(4), name, s, hue))
        if q.more:
            words.append((x + u(32) + width(name, s), cy - u(3.5), q.more, u(9), rgb(DIM)))
        words.append((x + w - u(12) - width(q.right, u(10)), cy - u(4), q.right, u(10), rgb(ACCENT_HI) if q.lead else rgb(DIM)))
        y1 = y0


def tint(L, o):
    """La couleur de l'étiquette d'un calque ou d'un dossier"""
    c = _folder(o)
    return L.t.FOLDER_TINTS.get(c.color_tag, rgb(KEY)[:3]) + (1,) if c else L.t.tint_of(o) + (1,)


def register():
    liste_survol.pauses.append(hold)
    liste_survol.rests.append(rest)
    tl_survol.taps.insert(0, press)
    tl_survol.over.append(draw)
    tl_survol.menus.append(close)
    bpy.app.handlers.animation_playback_pre.append(_plays)


def unregister():
    close()
    liste_survol.pauses.remove(hold)
    liste_survol.rests.remove(rest)
    tl_survol.taps.remove(press)
    tl_survol.over.remove(draw)
    tl_survol.menus.remove(close)
    bpy.app.handlers.animation_playback_pre.remove(_plays)
