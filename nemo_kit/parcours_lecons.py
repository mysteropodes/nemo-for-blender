"""Les leçons des parcours guidés : textes, gestes attendus et compo d'exemple. Premiers pas, timeline, composition, et l'ordre des sujets.
Le moteur est dans parcours.py, de quoi écrire une étape dans parcours_gestes.py, les autres leçons dans parcours_lecons_outils.py."""
import bpy
from . import parcours_lecons_copie as copie, parcours_lecons_vite as fast, parcours_lieux as at, viewer
from .parcours_gestes import (Course, LOC, OPA, ROT, S, SCA, Step, bigger, choose, every, fewer, folder, head, is_picked, key, keys, more, number, off, pick, picked, playing, pose, show, shows, spans, take,
                              yes, zoom)
from .parcours_lecons_088 import leaving, lighting
from .parcours_lecons_2d import color, cycle
from .parcours_lecons_cache import adjusting, matting
from .parcours_lecons_calques import blending, masking, nesting, points
from .parcours_lecons_cherche import finding
from .parcours_lecons_coloriage import following
from .parcours_lecons_copies import cloning, shading, sharing
from .parcours_lecons_3d import material3d, objects3d
from .parcours_lecons_decor import backdrop, framing
from .parcours_lecons_dosage import dosing
from .parcours_lecons_edit import editing
from .parcours_lecons_ecrire import writing
from .parcours_lecons_entrees import letters_in, presets
from .parcours_lecons_expr import tracing, writing as formula
from .parcours_lecons_feuille import exposing
from .parcours_lecons_frappe import keying
from .parcours_lecons_liquide import merging
from .parcours_lecons_lasso import cutting
from .parcours_lecons_modele import model
from .parcours_lecons_outils import between, choosing, drawing, effect, effect_keys, frames2d, pen, typing
from .parcours_lecons_palette import swatches
from .parcours_lecons_rendu import rendering
from .parcours_lecons_texte import underlining
from .parcours_lecons_voix import voicing
from .parcours_lecons_volume import bending, filming
from .parcours_lecons_vue import beyond
from .parcours_lieux import obj, shape, words
from .comp import frame
from .reperes import T
from .vue_prise import libre


# ================================================================ Timeline
def one_disc(s):
    shape("Soleil", "ELLIPSE", 190, (300, 400), at.SUN)


def _disc_shown():
    return show("Soleil", LOC)


def _first_key():
    return every(show("Soleil", LOC), key("Soleil", LOC, 0), len(keys("Soleil", LOC)) < 2 and head(0))


def _at_one():
    return every(_first_key(), len(keys("Soleil", LOC)) < 2 and head(25))


def _two_keys():
    if len(keys("Soleil", LOC)) > 1:
        return show("Soleil", LOC)
    return every(_first_key(), key("Soleil", LOC, 25, (980, 400)), head(25))


def eased(name, prop):
    """Les clés adoucies : leur courbe n'est plus celle du départ"""
    o = obj(name)
    return tuple((k.interpolation, round(k.handle_right.x - k.co.x, 2), round(k.handle_right.y - k.co.y, 2)) for c in (T().curves_for(o, prop, None) if o else ()) for k in c.keyframe_points)


first_keys = Course("cles", "Premières clés", one_disc, [
    Step("Choisis le calque", "Clique sur Soleil, dans la liste des calques.",
         lambda: at.label("Soleil"), is_picked("Soleil"), yes, lambda: pick()),
    Step("Ouvre sa position", "Appuie sur ‹P›. La ligne Position s'ouvre sous le calque.",
         lambda: at.line("Soleil", LOC) if shows("Soleil", LOC) else at.line("Soleil"), lambda: shows("Soleil", LOC), yes, lambda: pick("Soleil")),
    Step("Pose une première clé", "Clique sur le chronomètre. Une clé se pose à la tête de lecture.",
         lambda: at.spot("Soleil", "WATCH", LOC), lambda: keys("Soleil", LOC), more, lambda: every(_disc_shown(), not keys("Soleil", LOC) and head(0))),
    Step("Change de moment", "Clique dans la règle, vers 1 seconde. La tête de lecture y va.",
         lambda: at.ruler(25), lambda: S().frame_current, lambda was, now: abs(now - was) >= 5, _first_key),
    Step("Déplace le soleil", "Tire-le vers la droite, dans la compo. La deuxième clé se pose toute seule.",
         lambda: at.layer("Soleil"), lambda: keys("Soleil", LOC), more, _at_one),
    Step("Choisis les deux clés", "Clique sur le mot Position : toutes ses clés sont choisies.",
         lambda: at.label("Soleil", LOC) + at.key("Soleil", LOC), lambda: sum(k for _f, k in T().key_marks(obj("Soleil"), LOC, None)), lambda was, now: now >= 2 and now > was,
         lambda: every(_two_keys(), T().drop_keys(bpy.context))),
    Step("Adoucis", "Le soleil part et s'arrête déjà en douceur. ‹F9› remet cet adouci, 33 %, sur les clés choisies.",
         lambda: at.key("Soleil", LOC), lambda: eased("Soleil", LOC), None, lambda: every(_two_keys(), choose("Soleil", LOC))),
    Step("Regarde", "Lance la lecture, en haut de la timeline.",
         lambda: at.play(), playing, yes, _two_keys),
], end="Une propriété, deux clés, un lissage : c'est la base de tout.", tip="Poser deux clés, adoucir et lire")


# ================================================================ Premiers pas
def sun_and_word(s):
    shape("Soleil", "ELLIPSE", 220, (420, 400), at.SUN)
    words("Bonjour", 130, (840, 400))


tour = Course("tour", "Le tour de l'écran", sun_and_word, [
    Step("Les calques", "Ils sont dans la timeline. Clique sur Soleil.",
         lambda: at.label("Soleil"), is_picked("Soleil"), yes, lambda: pick()),
    Step("Ses réglages", "Le volet Propriétés montre le calque choisi. Tire un des nombres de l'échelle.",
         lambda: at.pane("Propriétés", "AK_PT_selected"), lambda: (pose("Soleil", SCA), pose("Soleil"), pose("Soleil", ROT)), None, lambda: pick("Soleil")),
    Step("La compo", "Tout se déplace à la souris. Tire le soleil.",
         lambda: at.layer("Soleil"), lambda: pose("Soleil"), None, lambda: every(pick("Soleil"), take("SELECT"))),
    Step("Le temps", "Clique ou glisse dans la règle : la tête de lecture suit.",
         lambda: at.ruler(), lambda: S().frame_current, lambda was, now: abs(now - was) >= 3),
    Step("Masque un calque", "L'œil le cache, un autre clic le montre.",
         lambda: at.spot("Soleil", "EYE"), lambda: obj("Soleil").ak_visible, None),
    Step("Reviens en arrière", "‹Cmd+Z› annule la dernière action, autant de fois que tu veux.",
         lambda: at.line("Soleil"), lambda: obj("Soleil").ak_visible, yes, lambda: hide("Soleil")),
], end="Une commande t'échappe ? ‹Ctrl+Espace› la cherche par son nom. Et les onglets des volets se montrent aussi en icônes, ou à gauche : menu Fenêtre, Disposition.", tip="Les calques, la compo, les propriétés et le temps")


def hide(name):
    o = obj(name)
    if not o or not o.ak_visible:
        return False
    bpy.ops.ed.undo_push(message="Leçon")               # le point où « annuler » revient
    o.ak_visible = False
    return True


# ================================================================ Timeline, suite
def moving_disc(s):
    shape("Soleil", "ELLIPSE", 190, (300, 400), at.SUN)
    o = obj("Soleil")
    key("Soleil", LOC, 0)
    key("Soleil", LOC, 50, (980, 400))
    o.scale = (.6, .6, 1)
    o.keyframe_insert(SCA, frame=0)
    o.scale = (1, 1, 1)
    o.keyframe_insert(SCA, frame=50)


def rows_of(name):
    return lambda: tuple(T().shown(obj(name)))


def only(*props):
    return lambda was, now: now != was and set(now) == set(props)


def folded(name="Soleil"):
    """Le calque choisi, toutes ses lignes fermées"""
    return every(pick(name), bool(T().shown(obj(name))) and (T().show(obj(name), ()), True)[1])


def _two_rows():
    return len(keys("Soleil", LOC)), len(keys("Soleil", SCA))


def _between():
    """Position et échelle ouvertes, la tête de lecture entre leurs clés"""
    return every(show("Soleil", LOC, SCA), any(abs(f - S().frame_current) < 1 for p in (LOC, SCA) for f in keys("Soleil", p)) and head(25))


letters = Course("touches", "Une lettre, une propriété", moving_disc, [
    Step("Position", "Appuie sur ‹P› : seule la position se montre.", lambda: at.line("Soleil"), rows_of("Soleil"), only(LOC), folded),
    Step("Échelle", "Appuie sur ‹S› : l'échelle prend sa place.", lambda: at.line("Soleil"), rows_of("Soleil"), only(SCA), lambda: show("Soleil", LOC)),
    Step("Ajoute la rotation", "‹Maj+R› garde l'échelle et ajoute la rotation.", lambda: at.line("Soleil"), rows_of("Soleil"), lambda was, now: len(now) > len(was) and ROT in now, lambda: show("Soleil", SCA)),
    Step("Opacité", "Appuie sur ‹T› pour l'opacité.", lambda: at.line("Soleil"), rows_of("Soleil"), only(OPA), lambda: pick("Soleil")),
    Step("Tout ce qui bouge", "Appuie sur ‹U› : seules les propriétés qui ont des clés se montrent.", lambda: at.line("Soleil"), rows_of("Soleil"), only(LOC, SCA), folded),
    Step("Pose deux clés d'un glissé", "Appuie sur le premier losange et glisse jusqu'au second : chaque ligne survolée prend sa clé.",
         lambda: at.spot("Soleil", "K_KEY", LOC) + at.spot("Soleil", "K_KEY", SCA), _two_rows, lambda was, now: all(a > b for a, b in zip(now, was)), _between),
    Step("Referme", "La même touche referme tout. Appuie encore sur ‹U›.", lambda: at.line("Soleil"), rows_of("Soleil"), lambda was, now: was and not now, lambda: show("Soleil", LOC, SCA)),
], end="‹P› ‹S› ‹R› ‹T› ‹U› : une lettre par propriété.", tip="P, S, R, T, U, et les losanges")


def two_discs(s):
    shape("Lune", "ELLIPSE", 150, (860, 320), at.SKY)
    shape("Soleil", "ELLIPSE", 220, (440, 400), at.SUN)


edges = Course("bornes", "Entrées et sorties", two_discs, [
    Step("Raccourcis le calque", "Tire le bout droit de sa barre vers la gauche.",
         lambda: at.bar("Soleil", "OUT"), lambda: spans("Soleil"), lambda was, now: now[1] < was[1]),
    Step("Décale-le", "Tire la barre par son milieu : tout le calque se déplace dans le temps.",
         lambda: at.bar("Soleil"), lambda: spans("Soleil"), lambda was, now: now[0] != was[0] and now[1] - now[0] == was[1] - was[0], lambda: shorten("Soleil", 0, 45)),
    Step("Commence ici", "‹[› amène le début du calque à la tête de lecture. Sur un clavier AZERTY, fais ‹Maj+I›.",
         lambda: at.line("Lune"), lambda: spans("Lune"), lambda was, now: now[0] != was[0] and now[0] == S().frame_current, lambda: every(pick("Lune"), head(40))),
    Step("Coupe ici", "‹Alt+]› coupe la fin du calque à la tête de lecture. Sur un clavier AZERTY, fais ‹Alt+O›.",
         lambda: at.line("Soleil"), lambda: spans("Soleil"), lambda was, now: now[1] < was[1], lambda: every(shorten("Soleil", 10, 90), pick("Soleil"), head(60))),
    Step("Scinde en deux", "‹Cmd+Maj+D› coupe le calque en deux à la tête de lecture.",
         lambda: at.line("Lune"), number, bigger, lambda: every(shorten("Lune", 10, 90), pick("Lune"), head(40))),
], end="Un calque n'existe que sous sa barre.", tip="Raccourcir, décaler, couper et scinder un calque")


def shorten(name, a, b):
    o = obj(name)
    if not o or spans(name) == (a, b):
        return False
    o.ak_duree = True
    T().set_span(o, a, b)
    return True


def earth_and_moon(s):
    shape("Lune", "ELLIPSE", 90, (860, 250), (.75, .77, .82))
    shape("Planète", "ELLIPSE", 260, (560, 400), at.SKY)


def tie():
    a, b = obj("Lune"), obj("Planète")
    if not a or not b or a.parent == b:
        return False
    T().attach(a, b)
    return True


def mother(name):
    o = obj(name)
    return o.parent.name if o and o.parent else ""


family = Course("parents", "Parents", earth_and_moon, [
    Step("Attache la lune", "Tire le tire-bouchon de Lune jusqu'au nom Planète.",
         lambda: at.column("Lune", "parent", 18) + at.label("Planète"), lambda: mother("Lune"), yes),
    Step("Déplace la planète", "Tire-la dans la compo : la lune suit.",
         lambda: at.layer("Planète"), lambda: pose("Planète"), None, lambda: every(tie(), pick("Planète"), take("SELECT"))),
    Step("Tourne la planète", "Tire la valeur de Rotation : la lune tourne autour.",
         lambda: at.value("Planète", ROT), lambda: pose("Planète", ROT), None, lambda: every(tie(), show("Planète", ROT))),
    Step("Détache la lune", "Clique sur le nom de son parent, puis choisis Aucun.",
         lambda: at.column("Lune", "parent", 104), lambda: mother("Lune"), off, lambda: tie()),
], end="L'enfant suit son parent, jamais l'inverse.", tip="Lier un calque à un autre")


def three(s):
    for n, k, x, c in (("Vert", "RECT", 940, at.LEAF), ("Bleu", "RECT", 640, at.SKY), ("Orange", "ELLIPSE", 340, at.SUN)):
        shape(n, k, 190, (x, 380), c)


def group(opened=None, inside=False):
    """Un dossier avec deux calques, ouvert ou fermé"""
    from . import dossier_ouvert, folders
    c, done = folder(), False
    if c is None:
        c, done = folders.new(bpy.context, [obj("Orange"), obj("Bleu")]), True
    if opened is not None and c.ak_ouvert != opened:
        c.ak_ouvert, done = opened, True
        T().refresh_visibility(S())
        T().redraw()
    if bool(S().ak_dans) != inside:
        dossier_ouvert.enter(bpy.context, c if inside else None)
        done = True
    return done


def carried():
    """Où est le dossier : le nul qui le porte"""
    from . import dossier
    k = dossier.ctl(folder()) if folder() else None
    return tuple(round(v, 3) for v in k.location) if k else ()


def named():
    """Le nom du dossier, ou de quoi repartir s'il n'est plus là"""
    c = folder()
    if c is None:
        raise at.Away("Le dossier de l'exemple a été supprimé.", "Recommencer la leçon", at.again)
    return c.name


boxes = Course("dossiers", "Dossiers et compos", three, [
    Step("Choisis deux calques", "Clique sur Orange, puis ‹Maj›+clic sur Bleu.",
         lambda: at.label("Orange") + at.label("Bleu"), picked, lambda was, now: len(now) == 2 and now != was, lambda: pick()),
    Step("Range-les", "‹Cmd+G› les met dans un dossier. ‹Cmd+Maj+C› fait une précomposition.",
         lambda: at.label("Orange") + at.label("Bleu"), lambda: bool(folder()), yes, lambda: pick("Orange", "Bleu") if not folder() else False),
    Step("Ferme le dossier", "Clique sur son triangle.",
         lambda: at.spot(named(), "TWIRL"), lambda: folder().ak_ouvert if folder() else None, off, lambda: group(True)),
    Step("Bouge-le d'un bloc", "Fermé, il se comporte comme un seul calque. Tire-le dans la compo.",
         lambda: at.both("Orange", "Bleu"), carried, None, lambda: every(group(False), take("SELECT"))),
    Step("Entre dedans", "Double-clique sur son nom : tu ne vois plus que lui.",
         lambda: at.label(named()), lambda: bool(S().ak_dans), yes, lambda: group(False)),
    Step("Ressors", "Clique sur l'onglet Exemple.",
         lambda: at.tab(S().name), lambda: bool(S().ak_dans), off, lambda: group(inside=True)),
], end="Un dossier a sa position, son échelle et ses effets, comme une précomposition.", tip="Grouper des calques et ouvrir le groupe")


def graph(on=True):
    if S().ak_graph == on:
        return False
    S().ak_graph = on
    return True


def ready_graph(kind=None):
    if kind and S().ak_graph_kind != kind:
        S().ak_graph_kind = kind
    return every(show("Soleil", LOC), choose("Soleil", LOC), graph())


curve = Course("graphe", "Le graphe", moving_disc, [
    Step("Choisis la propriété", "Clique sur le mot Position.",
         lambda: at.label("Soleil", LOC), lambda: sum(k for _f, k in T().key_marks(obj("Soleil"), LOC, None)), lambda was, now: now > was, lambda: every(show("Soleil", LOC), T().drop_keys(bpy.context), graph(False))),
    Step("Ouvre le graphe", "‹Maj+F3› passe des barres aux courbes.",
         lambda: at.body(), lambda: S().ak_graph, yes, lambda: every(show("Soleil", LOC), choose("Soleil", LOC), graph(False))),
    Step("Adoucis", "La courbe est déjà douce aux deux bouts. ‹F9› remet cet adouci, 33 %, sur les clés choisies.",
         lambda: at.body(), lambda: eased("Soleil", LOC), None, lambda: ready_graph("VALUE")),
    Step("Montre la vitesse", "Clique sur Vitesse : plus la courbe est haute, plus ça va vite.",
         lambda: at.speed(), lambda: S().ak_graph_kind, lambda was, now: now == "SPEED" != was, lambda: ready_graph("VALUE")),
    Step("Reviens aux barres", "‹Maj+F3› referme le graphe.",
         lambda: at.body(), lambda: S().ak_graph, off, lambda: ready_graph()),
], end="Tire les poignées d'une clé pour régler son départ et son arrivée.", tip="Valeur, vitesse et lissage")


# ================================================================ Composition
def look_at_all():
    at.fit()
    return False


def off_center():
    """À combien de points le milieu de la compo est du milieu de ce qu'on voit"""
    a, r, r3 = viewer.window(bpy.context)
    f, (x0, y0, x1, y1) = frame(bpy.context, r, r3), libre(a)
    return max(abs(f[0] + f[2] - x0 - x1), abs(f[1] + f[3] - y0 - y1)) / 2 if f else 1e6


def away_from_center():
    a, _r, r3 = viewer.window(bpy.context)
    if off_center() < 6 and zoom() < 150:
        r3.view_camera_offset = .12, -.08
        viewer.set_percent(bpy.context, 170)
        r3.view_camera_offset = .12, -.08
        a.tag_redraw()
    return False


def shift():
    return tuple(round(v, 3) for v in viewer.window(bpy.context)[2].view_camera_offset)


seeing = Course("vue", "Zoomer et cadrer", sun_and_word, [
    Step("Approche-toi", "Appuie sur la touche ‹.› avec la souris sur la compo.", lambda: at.canvas(), zoom, bigger, look_at_all),
    Step("Recule", "La touche ‹,› dézoome.", lambda: at.canvas(), zoom, fewer),
    Step("Prends la main", "Appuie sur ‹H›, puis tire la vue.", lambda: at.canvas(), shift, None, look_at_all),
    Step("Au chiffre près", "Le pourcentage est ici. Ouvre le menu et choisis 50 %.", lambda: at.footer("zoom"), zoom, lambda was, now: now != was and abs(now - 50) < 1),
    Step("Tout voir", "Le même menu a Adapter à la fenêtre.", lambda: at.footer("zoom"), lambda: (zoom(), shift()), lambda was, now: now != was and off_center() < 6, away_from_center),
], end="La vue change, jamais le rendu.", tip="Zoom, main et cadrage")


def region_box(on):
    r = S().render
    if r.use_border == on:
        return False
    if on:
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = .15, .55, .2, .8
    r.use_border = on
    return True


display = Course("affichage", "Grille, zone et résolution", sun_and_word, [
    Step("Pose la grille", "Ouvre ce menu et coche Grille.",
         lambda: at.footer("guides"), lambda: S().ak_grid, yes),
    Step("Vois la transparence", "Ce damier remplace le fond de la compo.",
         lambda: at.footer("alpha"), lambda: S().ak_alpha, None),
    Step("Allège l'aperçu", "Ce menu baisse la résolution. Choisis Demi : l'aperçu est plus fluide.",
         lambda: at.footer("res"), lambda: S().render.preview_pixel_size, None),
    Step("Limite l'affichage", "Clique sur Zone cible, puis trace un cadre dans la compo.",
         lambda: at.footer("roi") + at.framed(), lambda: S().render.use_border, yes, lambda: region_box(False)),
    Step("Enlève la zone", "Un deuxième clic montre à nouveau toute la compo.",
         lambda: at.footer("roi"), lambda: S().render.use_border, off, lambda: region_box(True)),
], end="Ces réglages ne changent que l'aperçu, pas tes exports.", tip="Grille, transparence, résolution et zone cible")


# ================================================================
THEMES = [("Premiers pas", [tour, finding]),
          ("Timeline", [first_keys, letters, copie.copying, leaving, edges, family, boxes, nesting, fast.layers, curve, tracing, formula]),
          ("Composition", [seeing, display, beyond, blending, matting, sharing, editing, voicing, rendering]),
          ("Outils", [choosing, drawing, pen, points, masking, bending, typing, underlining, writing, keying, letters_in, swatches]),
          ("Effets et propriétés", [effect, fast.fx_fast, effect_keys, shading, cloning, adjusting, merging, dosing, presets]),
          ("Animation 2D", [frames2d, cutting, between, cycle, exposing, color, following, backdrop, framing]),
          ("3D", [lighting, filming, model, objects3d, material3d])]
COURSES = {}


def _link():
    L = [c for _t, C in THEMES for c in C]
    for theme, C in THEMES:
        for c in C:
            c.theme = theme
    for a, b in zip(L, L[1:]):
        a.next = b.name
    COURSES.update((c.name, c) for c in L)


_link()
