"""Les zones de l'écran, chacune sous un nom : « VIEW » la compo, « TIME » la timeline, « KEASE », « L », « R », « G1 »… les groupes de volets, le type d'éditeur pour le reste.
Et les passages d'un arbre de zones à un autre (dispo_arbre), en laissant en place tout ce qui peut y rester."""
import math

import bpy
from . import dispo_arbre as arbre, edit_mode, kease, largeurs, panes, reperes, voir

GENRES = {"VIEW_3D": "VIEW", "DOPESHEET_EDITOR": "TIME"}
POIDS = {"VIEW": 1000, "TIME": 60, "KEASE": 9}          # ce qu'on tient à ne pas refermer : la vue, puis la timeline (défilement, zoom)
MIN = 60                                                # points d'interface : en dessous, une zone ne se coupe plus


# ---------------------------------------------------------------- lire
def groupe(k):
    """Ce nom est-il celui d'un groupe de volets ?"""
    return k in ("L", "R") or k[:1] == "G" and k[1:].isdigit()


def _graphe(screen, a):
    """La timeline passée à l'éditeur de graphes de Blender reste la timeline : elle en reviendra"""
    if edit_mode.ici(a):                                # la timeline, le temps du mode Edit
        return "TIME"
    if a.type == "GRAPH_EDITOR" and any(s.type == "DOPESHEET_EDITOR" for s in a.spaces) and not any(q.type == "DOPESHEET_EDITOR" for q in screen.areas):
        return "TIME"
    return ""


def zones(screen):
    """{nom: zone}. La plus grande vue est la compo ; une deuxième zone du même genre porte un numéro"""
    out = {}
    for a in sorted(screen.areas, key=lambda a: (reperes.a_blender(a.spaces.active), -a.width * a.height)):      # la Dope Sheet gardée pour Blender n'est jamais la timeline
        # "" : un projet fait avec Kease, ouvert là où il n'est pas ; sous ce nom, la disposition refermera sa zone
        k = panes.side_of(a) or voir.nom_de(a) or (GENRES.get(a.type) or _graphe(screen, a) or ("KEASE" if a.ui_type in {kease.TREE, ""} else a.ui_type))
        n = 2
        while k in out:
            k, n = f"{k.partition('#')[0]}#{n}", n + 1
        out[k] = a
    return out


def boites(screen):
    """{nom: (x0, y0, x1, y1)}, ou None si Blender n'a pas fini de placer les zones"""
    R = {k: (a.x, a.y, a.x + a.width, a.y + a.height) for k, a in zones(screen).items()}
    if not R or any(a.width < 2 or a.height < 2 for a in screen.areas):
        return None
    x0, y0, x1, y1 = arbre.cadre(R)
    plein = sum((q[2] - q[0]) * (q[3] - q[1]) for q in R.values()) / max(1, (x1 - x0) * (y1 - y0))
    return R if .9 < plein <= 1.0001 else None


def lit(screen, comme=None):
    """L'arbre de cet écran. « comme » : celui qu'on attend ; s'il convient, on ne relit que ses tailles"""
    R, u = boites(screen), bpy.context.preferences.system.ui_scale
    if R is None:
        return None
    if comme and set(arbre.feuilles(comme)) == set(R) and arbre.conforme(comme, R):
        return arbre.mesure(comme, R, u)
    return arbre.lit(R, u)


def ctx(w, a, kind="WINDOW"):
    return bpy.context.temp_override(window=w, screen=w.screen, area=a, region=next(r for r in a.regions if r.type == kind))


# ---------------------------------------------------------------- la compo et la timeline gardent leur vue quand elles changent de place ou de fenêtre
GARDE = ("VIEW", "TIME")
PARTS = (None, "dopesheet", "shading", "overlay", "region_3d")      # ce qui se règle dans un éditeur, et ses sous-parties
COTES = ("HEADER", "TOOL_HEADER", "FOOTER", "TOOLS", "UI")          # régions qui ont un côté, qu'une commande retourne
FIXES = {"view_matrix", "perspective_matrix", "window_matrix", "is_perspective", "is_orthographic_side_view"}       # se déduisent du reste


def _releve(a):
    """L'état d'un éditeur qu'on va refermer"""
    sp, out = a.spaces.active, {"sp": {}, "vue": {}, "larges": {}, "cotes": {r.type: r.alignment for r in a.regions if r.type in COTES}}
    for n in PARTS:
        q = getattr(sp, n, None) if n else sp
        d = out["sp"].setdefault(n, {})
        for p in q.bl_rna.properties if q else ():
            if not p.is_readonly and p.identifier not in FIXES and p.type in {"BOOLEAN", "INT", "FLOAT", "ENUM", "STRING"}:
                v = getattr(q, p.identifier)
                d[p.identifier] = tuple(v) if getattr(p, "is_array", False) else v
    for r in a.regions:
        if r.type in {"WINDOW", "CHANNELS"} and r.width > 1:
            v = (*r.view2d.region_to_view(0, 0), *r.view2d.region_to_view(r.width, r.height))
            if all(map(math.isfinite, v)):              # une zone jamais dessinée n'a pas encore de vue
                out["vue"][r.type] = v
        out["larges"][r.type] = largeurs.largeur(r)
    return out


def releve(w):
    """{nom: état} de la compo et de la timeline de cette fenêtre"""
    return {k: _releve(a) for k, a in zones(w.screen).items() if k in GARDE}


def rend(w, k, etat):
    a = zones(w.screen).get(k)
    if a:
        yield from _rend(w, a, etat)


def _rend(w, a, etat):
    """Remet l'état relevé ; un dessin doit passer avant de remettre la vue"""
    sp = a.spaces.active
    with largeurs.chez(a):
        for n, d in etat["sp"].items():
            q = getattr(sp, n, None) if n else sp
            for k, v in d.items() if q else ():
                try:
                    ici = getattr(q, k)
                    if (tuple(ici) if isinstance(v, tuple) else ici) != v:
                        setattr(q, k, v)
                except (AttributeError, TypeError, ValueError):
                    pass
    yield
    for r in a.regions:
        if etat["cotes"].get(r.type, r.alignment) != r.alignment:
            with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):
                bpy.ops.screen.region_flip()
    yield
    for r in a.regions:
        if r.type == "CHANNELS" and etat["larges"].get(r.type):
            largeurs.regle(a, r, etat["larges"][r.type])
    yield .02
    for r in a.regions:
        v = etat["vue"].get(r.type)
        if v and r.width > 1:
            x0, y0 = r.view2d.view_to_region(v[0], v[1], clip=False)
            x1, y1 = r.view2d.view_to_region(v[2], v[3], clip=False)
            if r.type == "WINDOW" and x1 - x0 > 4:
                with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):
                    bpy.ops.view2d.zoom_border("EXEC_REGION_WIN", xmin=x0, xmax=x1, ymin=0, ymax=r.height, wait_for_input=False)


# ---------------------------------------------------------------- écrire
def marque(screen):
    """Écrit leur nom dans les colonnes d'un projet d'avant : ensuite, on peut les déplacer sans les confondre"""
    L = [(a, panes.side_of(a)) for a in screen.areas]
    for a, k in L:
        if k and a.spaces.active.dopesheet.filter_text != "§" + k:
            a.spaces.active.dopesheet.filter_text = "§" + k


def habille(a, k):
    """Donne à une zone l'éditeur que dit son nom"""
    with largeurs.chez(a):
        _habille(a, k.partition("#")[0])


def _habille(a, q):
    if groupe(q):
        a.type = "NLA_EDITOR"
        sp = a.spaces.active
        sp.show_region_ui, sp.show_region_header = True, False
        for n in ("show_region_channels", "show_region_footer"):
            if hasattr(sp, n):
                setattr(sp, n, False)
        sp.dopesheet.show_scenes, sp.dopesheet.filter_text = False, "§" + q       # le nom du groupe : il suit la zone jusque dans le projet enregistré
    elif voir.est(q):
        voir.habille(a, q)
    elif q == "KEASE":
        a.ui_type = kease.TREE
        a.spaces.active.show_region_ui = a.spaces.active.show_region_toolbar = False
    else:
        neuve = q == "VIEW" and all(s.type != "VIEW_3D" for s in a.spaces)
        a.ui_type = {"VIEW": "VIEW_3D", "TIME": "DOPESHEET"}.get(q, q)
        if neuve:                                       # comme la compo du kit, en attendant que ses réglages lui soient rendus
            a.spaces.active.region_3d.view_perspective, a.spaces.active.shading.type = "CAMERA", "MATERIAL"


def _pret(w, n=60):
    """Attend que Blender ait placé toutes les zones"""
    yield
    while n and boites(w.screen) is None:
        n -= 1
        yield


def ferme(w, a):
    with ctx(w, a):
        bpy.ops.screen.area_close()


def _coupe(w, a, sens, part):
    """Coupe une zone ; part : ce que prend la nouvelle, à gauche ou en bas si elle est positive, à droite ou en haut sinon. Elle fait toujours moins de la moitié, c'est ainsi que Blender choisit laquelle est neuve"""
    p, old = min(.49, abs(part)), {q.as_pointer() for q in w.screen.areas}
    with ctx(w, a):
        bpy.ops.screen.area_split("EXEC_DEFAULT", direction="VERTICAL" if sens == "c" else "HORIZONTAL", factor=p if part > 0 else 1 - p)
    return next((q for q in w.screen.areas if q.as_pointer() not in old), None)


def _signe(cote, part):
    return part if cote in ("gauche", "bas") else -part


def ouvre(w, k, contre, cote, part):
    """Ouvre une zone d'un côté de ses voisines. Plusieurs voisines : chacune donne une bande, puis les bandes se réunissent"""
    R, Z, d = boites(w.screen), zones(w.screen), arbre.COTES[cote][0]
    if R is None:
        return
    L = [q for q in contre if q in Z]
    if len(L) == 1:
        a = _coupe(w, Z[L[0]], d, _signe(cote, part))
        if a:
            habille(a, k)
            yield from _pret(w)
        return
    x0, y0, x1, y1 = arbre.cadre(R, L)
    i, bord = {"gauche": (0, x0), "bas": (1, y0), "droite": (2, x1), "haut": (3, y1)}[cote]
    T = sorted((q for q in L if abs(R[q][i] - bord) < 3), key=lambda q: R[q][1 if d == "c" else 0])
    long = lambda q: R[q][2] - R[q][0] if d == "c" else R[q][3] - R[q][1]
    t, B = min(part * (x1 - x0 if d == "c" else y1 - y0), *(long(q) * .48 for q in T)), []
    for q in T:
        a = _coupe(w, Z[q], d, _signe(cote, t / long(q)))
        if a:
            habille(a, k)                               # toutes le même nom : zones() les numérote
            B.append(a)
        yield from _pret(w)
    while len(B) > 1:
        a, b = B[0], B.pop(1)
        with bpy.context.temp_override(window=w, screen=w.screen, area=a):
            bpy.ops.screen.area_join("EXEC_DEFAULT", source_xy=(a.x + a.width // 2, a.y + a.height // 2), target_xy=(b.x + b.width // 2, b.y + b.height // 2))
        yield from _pret(w)


def ajuste(w, cible, tours=4):
    """Amène chaque bord à la place que dit l'arbre"""
    u = bpy.context.preferences.system.ui_scale
    for _ in range(tours):
        R = boites(w.screen)
        if R is None or set(R) != set(arbre.feuilles(cible)) or not arbre.conforme(cible, R):
            return
        V, mu = arbre.rects(cible, arbre.cadre(R), _ecart(cible, R), u), False
        for d, A, B in arbre.coupes(cible):
            fin, deb = (2, 0) if d == "c" else (1, 3)
            ici = max(R[k][2] for k in A) if d == "c" else min(R[k][1] for k in A)
            la = max(V[k][2] for k in A) if d == "c" else min(V[k][1] for k in A)
            autre = min(R[k][deb] for k in B) if d == "c" else max(R[k][deb] for k in B)
            if abs(la - ici) < 4:
                continue
            q = R[next(k for k in A if R[k][fin] == ici)]
            m = (ici + autre) / 2
            mu |= largeurs.pousse(w, m if d == "c" else (q[0] + q[2]) / 2, (q[1] + q[3]) / 2 if d == "c" else m, la - ici)
        if not mu:
            return
        yield from _pret(w)


def _ecart(n, R):
    """L'espace que Blender laisse entre deux zones"""
    for d, A, B in arbre.coupes(n):
        return min(R[k][0] for k in B) - max(R[k][2] for k in A) if d == "c" else min(R[k][1] for k in A) - max(R[k][3] for k in B)
    return 0


def vers(w, cible):
    """Passe de l'écran affiché à cet arbre. Rien ne bouge de ce qui est déjà bien placé ; la compo ne se referme que si elle change de fenêtre"""
    if boites(w.screen) is None:
        yield from _pret(w)
    la, Z = lit(w.screen, cible), zones(w.screen)
    veut = arbre.feuilles(cible)
    if la is None:                                      # zones en moulinet, faites à la main : on ne garde que la plus précieuse
        la = max((k for k in Z if k in veut), key=lambda k: POIDS.get(k, 1), default=next(iter(Z)))
    if arbre.forme(la) != arbre.forme(cible):
        reste = arbre.restent(la, cible, lambda k: POIDS.get(k, 1))
        if not reste:                                   # rien de commun : une zone change d'habit
            k = next((k for k in Z if k not in ("VIEW", "TIME")), next(iter(Z)))
            habille(Z[k], veut[0])
            Z = {veut[0] if q == k else q: a for q, a in Z.items()}
            reste = {veut[0]}
        etats = {k: _releve(Z[k]) for k in Z if k in GARDE and k not in reste and k in veut}
        for _ in range(len(Z)):
            Z = zones(w.screen)                         # relu à chaque fois : refermer une zone peut en remplacer une autre en mémoire
            k = next((k for k in Z if k not in reste), None)
            if k is None:
                break
            ferme(w, Z[k])
            yield from _pret(w)
        for k, contre, cote, part in arbre.plan(reste, cible):
            yield from ouvre(w, k, contre, cote, part)
        yield from ajuste(w, cible)
        largeurs.suit()
        for k, e in etats.items():
            a = zones(w.screen).get(k)
            if a:
                yield from _rend(w, a, e)
    else:
        yield from ajuste(w, cible)
        largeurs.suit()
