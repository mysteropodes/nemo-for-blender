"""La liste de la timeline : la ligne d'un calque et celle d'un dossier, avec leurs colonnes de droite.
« L » est la liste en cours de dessin (skin.draw_list) : sa zone, ses colonnes, son crayon, ses mots et ses couleurs"""
from . import caches, columns, comp_lien, fx, index, mattes_image, multiparent, precomp, sound, tl_places, tl_rows, tl_survol, units
from .fusion_modes import NAMES as MODES
from .gfx import fit, icon, width
from .style import ACCENT, ACCENT_HI, BG, DIM, KEY, PANEL, PANEL3, TEXT, rgb
from .tl_places import EYE, LOCK, SOLO

INDENT = 14                                            # retrait d'un calque rangé dans un dossier


def type_icon(o):
    from .blending import image_node
    if o.get("ak_adjust"):
        return "ADJUST"
    if sound.pure(o):
        return "SOUND"
    return "IMAGE" if o.type == "MESH" and image_node(o) else o.type if o.type in {"MESH", "FONT", "CURVE", "EMPTY", "CAMERA", "LIGHT"} else "AUTRE"


def hot(L, o, path=None, ci=None):
    """La case survolée de cette ligne, si la souris est dessus : son nom, et une case vide pour les autres lignes"""
    on = tl_survol.row == tl_survol.key(o, path, ci) and tl_survol.scroll == L.sc.ak_defile
    return (tl_survol.spot or ("",))[0] if on else None


def glow(L, o, y0, y1, path=None, ci=None):
    """La ligne sous la souris s'éclaire à peine, la case où un clic agit un peu plus"""
    k = hot(L, o, path, ci)
    if k is not None:
        L.p.rect(L.u(3), y0 + 1, L.w + L.u(9), y1 - 1, rgb(TEXT, .035), L.u(5))
        if k:
            L.p.rect(tl_survol.spot[1], y0 + L.u(4), tl_survol.spot[2], y1 - L.u(4), rgb(TEXT, .1), L.u(4))
    return k


def switch(L, k, x, cy, size, on, hue, over, grey=False):
    """Œil, solo, cadenas : l'icône allumée, un point éteint, et l'icône en pâle sous la souris pour dire ce qu'un clic fera"""
    if on or over == k:
        icon(L.p, k, x, cy, size, (L.faint if grey else hue) if on else L.faint, L.u(1.2))
    else:
        L.p.dot(x, cy, L.u(1.5), L.faint)


# ---------------------------------------------------------------- les colonnes de droite, pareilles pour un calque et un dossier
def forms(o):
    """Ses modificateurs, sans l'encre ni le cache, qui ne sont pas des effets"""
    return [m for m in o.modifiers if m.name not in ("Encre", mattes_image.MOD)]


def effects(L, o, ty):
    """« fx » : allumé si un effet du calque l'est"""
    if "fx" in L.c:
        st = fx.stack(o)
        mods = forms(o)
        if st or mods:
            live = any(q[2] for q in st) if st else any(m.show_viewport for m in mods)
            L.say(L.c["fx"], ty, "fx", L.s, L.white if live else L.faint, center=True)


def matte(L, o, y0, y1, cy, ty):
    """Colonne Cache"""
    c, u, p = L.c, L.u, L.p
    if "matte" not in c or not (precomp.is_ctl(o) or mattes_image.can(o)):
        return
    x, P = c["matte"], caches.plain(o) if len(o.ak_mattes) else []
    n, q = len(P), P[0][1] if P else None
    icon(p, "WHIP", x + u(8), cy, u(6), L.white if n else L.dim, u(1.1))
    p.rect(x + u(18), y0 + u(4), x + c["mw"] - u(38 if n == 1 else 6), y1 - u(4), rgb(BG, .55), u(4))
    z = mattes_image.target(q) if q else None
    L.say(x + u(24), ty, fit("Pas de cache" if not n else z.name if n == 1 and z else f"{n} caches", u(10), c["mw"] - u(66 if n == 1 else 34)), u(10), L.white if n else L.dim)
    if n == 1:
        toggles(L, q, x, cy)


def toggles(L, q, x, cy):
    """Les deux bascules d'After : alpha ou luminance, puis inversé"""
    u, w = L.u, L.c["mw"]
    icon(L.p, "ALPHA" if q.mode == "ALPHA" else "LUMA", x + w - u(28), cy, u(6), L.white, u(1.2))
    icon(L.p, "INVERT", x + w - u(12), cy, u(6), rgb(ACCENT_HI) if q.invert else L.dim, u(1.2))


def parent(L, o, y0, y1, cy, ty):
    """Colonne Parent et lien"""
    c, u, p = L.c, L.u, L.p
    if c["pw"]:
        x, up = c["parent"] + u(8), precomp.up(o) or multiparent.on(o)
        if up:                     # un interrupteur allumé : ce calque a un parent
            p.rect(x - u(8), cy - u(8), x + u(8), cy + u(8), rgb(ACCENT), u(4))
        icon(p, "WHIP", x, cy, u(6), rgb("FFFFFF") if up else L.dim, u(1.1))
        p.rect(c["parent"] + u(18), y0 + u(4), c["parent"] + c["pw"] - u(4), y1 - u(4), rgb(BG, .55), u(4))
        L.say(c["parent"] + u(24), ty, fit(L.t.parent_name(o) if up else "Aucun", u(10), c["pw"] - u(32)), u(10), L.white if up else L.dim)


def tail(L, o, y0, y1, cy, ty):
    effects(L, o, ty)
    matte(L, o, y0, y1, cy, ty)
    parent(L, o, y0, y1, cy, ty)


def mode(L, m, y0, y1, cy, ty):
    """Colonne Mode : m porte le mode de fusion, une matière ou un dossier"""
    c, u = L.c, L.u
    if "mode" in c and m:
        L.p.rect(c["mode"], y0 + u(4), c["mode"] + c["modew"], y1 - u(4), rgb(BG, .55), u(4))
        L.say(c["mode"] + u(6), ty, fit(MODES.get(m.ak_mode, "Normal"), u(10), c["modew"] - u(20)), u(10), L.white if m.ak_mode != "NORMAL" else L.dim)
        icon(L.p, "OPEN", c["mode"] + c["modew"] - u(8), cy, u(5), L.dim, u(1.2))


def badges(L, x, cy):
    """Contre le bord droit du nom : sert de cache, guide, timide. Rend la place où le nom s'arrête"""
    c, u, at = L.c, L.u, L.c["name"]
    if "shy" in c:                                      # sa colonne : un clic l'allume
        icon(L.p, "SHY", c["shy"], cy, u(5), L.white if x.ak_shy else L.faint, u(1.1))
    for k, there, hue in (("MASK", x in L.masks, rgb(ACCENT_HI)), ("GUIDE", x.ak_guide, rgb(ACCENT_HI)), ("SHY", x.ak_shy and "shy" not in c, L.dim)):
        if there:
            at -= u(14)
            icon(L.p, k, at + u(5), cy, u(5 if k != "GUIDE" else 4.2), hue, u(1.1))
    return at


# ---------------------------------------------------------------- les deux lignes
def layer(L, i, o, y0, y1):
    """La ligne d'un calque ; i : son rang"""
    p, u, t, say, c, sc = L.p, L.u, L.t, L.say, L.c, L.sc
    cy, ty, sel, on, locked, dx = (y0 + y1) / 2, (y0 + y1) / 2 - u(4), o.select_get(), o.ak_visible, o.hide_select, INDENT * min(tl_rows.depth.get(o.name, 0), 6)
    p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(PANEL3 if sel else PANEL), u(5))
    if sel:
        p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(ACCENT, .34 if o == L.act else .2), u(5))
    over = glow(L, o, y0, y1)
    switch(L, "EYE", u(EYE), cy, u(6), on, L.white, over, o in L.hid)
    switch(L, "SOLO", u(SOLO), cy, u(8), o.ak_solo, rgb("E7C74C"), over)
    switch(L, "LOCK", u(LOCK), cy, u(6), locked, L.white, over, "ak_verrou" in o)
    on = on and o not in L.hid                          # éteint par son dossier : œil et nom grisés
    if dx:
        p.rect(u(tl_places.TYPE), y0, u(tl_places.TYPE) + 1, y1, rgb(DIM, .45))
    p.dot(u(tl_places.LABEL), cy, u(5), t.tint_of(o) + (1,))
    icon(p, "OPEN" if t.is_unfolded(o) else "SHUT", u(tl_places.TWIRL), cy, u(7), L.dim, u(1.4))
    icon(p, type_icon(o), u(tl_places.TYPE + dx), cy, u(6), L.dim if not on else L.white, u(1.2))
    say(u(tl_places.NUM), ty, str(i + 1), u(10), rgb(ACCENT_HI) if index.KEY in o and index.keyed(o) else L.dim)      # en couleur : son rang change dans le temps
    say(u(tl_places.NAME + dx), ty, fit(comp_lien.title(o), L.s, badges(L, o, cy) - u(tl_places.NAME + dx + 6)), L.s, L.white if on and not locked else L.dim)
    tail(L, o, y0, y1, cy, ty)
    columns.draw(c, say, sc, o, None, ty, u(10), locked)
    if "fx" in c and not sound.pure(o):
        icon(p, "CUBE", c["cube"], cy, u(6), L.white if units.is_3d(o) else L.faint, u(1.1))
        icon(p, "BLUR", c["blur"], cy, u(6), (L.white if sc.render.use_motion_blur else L.dim) if o.ak_flou else L.faint, u(1.1))
    mode(L, o.active_material if o.get("ak_calque") else None, y0, y1, cy, ty)


def folder(L, o, y0, y1, depth):
    """La ligne d'un dossier"""
    p, u, t, say = L.p, L.u, L.t, L.say
    cy, ty = (y0 + y1) / 2, (y0 + y1) / 2 - u(4)
    p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(PANEL3), u(5))
    if o in L.dirs:
        p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(ACCENT, .34), u(5))
    over = glow(L, o, y0, y1, t.ROW_FOLDER, depth)
    switch(L, "EYE", u(EYE), cy, u(6), not o.ak_hide, L.white, over)
    switch(L, "SOLO", u(SOLO), cy, u(8), o.ak_solo, rgb("E7C74C"), over)
    switch(L, "LOCK", u(LOCK), cy, u(6), o.ak_lock, L.white, over)
    col, dx = t.folder_tint(o, rgb(KEY)[:3]) + (1,), INDENT * min(depth or 0, 6)
    p.dot(u(tl_places.LABEL), cy, u(5), col)
    icon(p, "OPEN" if o.ak_ouvert else "SHUT", u(tl_places.TWIRL), cy, u(7), L.white, u(1.6))
    icon(p, "COMP" if comp_lien.shown(o) else "FOLDER", u(tl_places.TYPE + dx), cy, u(7), col)
    name, n = fit(comp_lien.title(o), u(12), badges(L, o, cy) - u(tl_places.NAME + dx + 30)), sum(not precomp.inner(x) for x in t.folder_layers(L.ctx, o))
    say(u(tl_places.NAME + dx), ty, name, u(12), L.dim if o.ak_hide else L.white)
    say(u(tl_places.NAME + dx + 8) + width(name, u(12)), ty, str(n), u(9), L.dim)
    if precomp.ctl(o):
        tail(L, precomp.ctl(o), y0, y1, cy, ty)
        mode(L, o, y0, y1, cy, ty)
        if "fx" in L.c:
            icon(p, "CUBE", L.c["cube"], cy, u(6), L.white if units.is_3d(precomp.ctl(o)) else L.faint, u(1.1))
    columns.draw(L.c, say, L.sc, precomp.ctl(o), o, ty, u(10), o.ak_lock)

