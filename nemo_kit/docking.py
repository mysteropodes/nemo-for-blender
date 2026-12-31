"""La disposition en cours : ses volets sont inscrits à leur place, la fenêtre et les fenêtres détachées la suivent, et ce que l'utilisateur change à la souris y est noté.
La disposition vaut pour tous les projets. Tant qu'on n'a rien déplacé, les volets sont ceux de toujours : même ordre, mêmes identifiants, rien n'est réinscrit."""
import copy
import hashlib
import json
import os
import bpy
from . import dispo_arbre as arbre, dispo_colonnes, dispo_fournies as fournies, dispositions, etapes, fenetres_os, floating, kease, largeurs, onglets_icones, panes, peek, rangement, units, vue_tournee, zones
from .dispositions import START, base, complete, ferme, fermes, fenetre, find, noms, origine, ou, ouvre, ramene, rend, tabs, tete, tidy

FILE = "disposition.json"
_class = {}                                             # volet : sa classe
_born = {}                                              # volet : ce que sa classe disait avant nous
_where = {}                                             # volet : son groupe, ou absent s'il est caché
_now, _saved = {}, {}                                   # disposition en cours ; classeur des dispositions, voir dispo_fournies
_nom = [fournies.STANDARD]                              # celle qu'on a choisie
_done = [""]                                            # disposition déjà inscrite
_vu = {"ecran": None, "taille": None, "neuve": None, "ecrit": True, "sel": "", "plies": set(), "pose": None, "ici": {}}      # ce que la veille a vu au tour d'avant


# ---------------------------------------------------------------- la disposition
def _path():
    return os.path.join(rangement.dossier(), FILE)


def keep():
    """Écrit la disposition en cours, avec ses changements, et toutes les autres"""
    _saved.setdefault(_nom[0], {})["la"] = fournies.copie(dispo_colonnes.note(_now))
    p, _vu["ecrit"] = _path(), True
    try:
        with open(p + ".neuf", "w", encoding="utf-8") as f:
            json.dump(fournies.fichier(_nom[0], _saved), f, ensure_ascii=False, indent=1)
        os.replace(p + ".neuf", p)                      # jamais un fichier à moitié écrit
    except OSError as e:
        print("Nemo Kit, disposition :", e)


def _relit():
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def home(tab):
    """Où se trouve aujourd'hui un onglet que le code appelle par son nom d'origine : (nom, groupe)"""
    k = next((tete(L) for q in START.values() for n, L in q if n == tab and tete(L) in _class), None)
    q = find(_now, k) if k and _now else None
    return (q[1][0], q[0]) if q else (tab, None)


def reveal(tab):
    """Un volet caché qu'on demande revient à sa place"""
    k = next((tete(L) for q in START.values() for n, L in q if n == tab), None)
    if k in _now.get("hidden", ()):
        montre(k)


def demande(tab):
    """Ouvre un onglet que le code appelle par son nom d'origine"""
    k = next((tete(L) for q in START.values() for n, L in q if n == tab), None)
    if k in _class:
        montre(k)


def here(cls, context):
    """Ce volet a-t-il sa place dans cette zone ?"""
    s = panes.side(context)
    return bool(s) and _where.get(cls.__name__) == s


def on_top():
    return bool(_now) and _now["bar"] == "TOP"


def nomme(z):
    """Le nom affiché d'une zone : celui de l'onglet qu'on y voit"""
    q = base(z)
    L = _now["G"].get(q) if _now else None
    if not L:
        return floating.PANES.get(q, q)
    return _now["devant"].get(q) or L[0][0]


# ---------------------------------------------------------------- inscrire les volets
def _places(d):
    return {k: g for g, t in tabs(d) for k in t[1]}


def _rank(d):
    """Ce qui décide du rangement des volets, sans la barre ni les zones"""
    return [[g, t[0], t[1]] for g, t in tabs(d)] + [["hidden", "", sorted(d["hidden"])]]


def _mark(d):
    a = _rank(d)
    return "" if a == _rank(tidy({})) and not _vu["sel"] else hashlib.md5((json.dumps(a) + _vu["sel"]).encode()).hexdigest()[:6]


def plie(d, k):
    """Replie un volet, ou le déplie"""
    d["plies"] = [q for q in d["plies"] if q != k] if k in d["plies"] else [*d["plies"], k]
    return d


def name(idname):
    """Le volet que Blender appelle ainsi : son identifiant porte la marque de la disposition"""
    return next((k for k in _class if idname == (k if not _done[0] else f"{k}_{_done[0]}")), None)


def _regions():
    """(groupe, région des volets) de toutes les fenêtres"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            g = panes.side_of(a)
            r = next((r for r in a.regions if r.type == "UI"), None) if g else None
            if r and r.width > 1:
                yield g, r


def _plies(d):
    """Les volets repliés : ce qu'on voit à l'écran, et pour les autres ce qu'on savait"""
    out = set(d["plies"])
    for _g, r in _regions():
        for q in peek.panels(r):
            k = name(q[0])
            if k:
                out.discard(k)
                out |= {k} if q[6] else set()
    return sorted(out)


def apply():
    """Réinscrit les volets à leur nouvelle place. Un identifiant propre à chaque disposition : Blender range alors les volets dans cet ordre, et retrouve l'état de chacun quand on y revient"""
    mark = _mark(_now)
    _where.clear()
    _where.update(_places(_now))
    if mark == _done[0]:
        return False
    shut = set(_now["plies"])
    order = [k for _s, t in tabs(_now) for k in t[1]] + list(_now["hidden"])
    for k in order:
        bpy.utils.unregister_class(_class[k])
    if not mark:                                        # la disposition d'usine : exactement ce que disent les classes
        _restore()
        order = list(_class)
    else:
        for i, k in enumerate(order):
            c, q = _class[k], find(_now, k)
            opt = set(_born[k].get("bl_options") or ()) - {"DEFAULT_CLOSED"}
            if q and (len(q[1][1]) > 1 or len(_now["G"][q[0]]) == 1 or q[1] != _now["G"][q[0]][0]):
                opt.discard("HIDE_HEADER")              # plusieurs volets dans l'onglet, ou un seul onglet, que Blender ne montre alors pas : il faut un titre pour les prendre. Et Blender met les volets sans titre avant tous les autres : ailleurs qu'en tête, l'onglet remonterait
            c.bl_idname, c.bl_category, c.bl_order, c.bl_options = f"{k}_{mark}", q[1][0] if q else _born[k]["bl_category"], i, opt | ({"DEFAULT_CLOSED"} if k in shut else set())
    onglets_icones.pose(tabs(_now), _class, origine)
    for k in order:
        bpy.utils.register_class(_class[k])
    _done[0] = mark
    return True


def _restore():
    for k, c in _class.items():
        for a in ("bl_idname", "bl_category", "bl_order", "bl_options"):
            if a in _born[k]["own"]:
                setattr(c, a, _born[k]["own"][a])
            elif a in vars(c):
                delattr(c, a)


# ---------------------------------------------------------------- changer de disposition
def commit(d, show=None, save=True):
    """Nouvelle disposition ; les volets bougent juste après, jamais pendant un dessin. show : le volet à mettre devant"""
    d = tidy(d)
    q = find(d, show) if show else None
    if q:
        d["devant"][q[0]] = q[1][0]
    _now.clear()
    _now.update(d)
    if save:
        keep()
    if not bpy.app.background:
        etapes.fais(_suit)


def a_jour():
    """Une copie de la disposition, avec ce que l'utilisateur vient de faire à la souris et que la veille n'a pas encore vu"""
    if bpy.app.background or etapes.occupe() or not _chez_nous() or _vu["ecran"] != _cle(floating.main()):
        return dispo_colonnes.note(copy.deepcopy(_now))
    return dispo_colonnes.note(_releve() or copy.deepcopy(_now))


def change(f, *args, show=None):
    """Applique une fonction de dispositions.py à la disposition en cours"""
    d = a_jour()
    f(d, *args)
    commit(d, show)


# ---------------------------------------------------------------- les dispositions gardées
def choisit(nom):
    """Passe à une autre disposition. Celle qu'on quitte garde ses changements"""
    if nom not in fournies.noms_de(_saved):
        return
    d = a_jour()
    _now.clear()
    _now.update(d)
    keep()
    _nom[0] = nom
    commit(dispo_colonnes.remet(_saved.get(nom, {}).get("la") or fournies.garde(_saved, nom)))


def revient():
    """La disposition en cours telle qu'elle est enregistrée"""
    commit(dispo_colonnes.remet(fournies.garde(_saved, _nom[0])))


def enregistre(nom=None):
    """Enregistre ce qu'on voit, sous ce nom ou sous celui de la disposition en cours"""
    d = a_jour()
    if nom and nom != _nom[0]:                          # celle d'où l'on part garde ce qu'on y a changé
        _saved.setdefault(_nom[0], {})["la"] = d
        _nom[0] = nom
    _saved.setdefault(_nom[0], {})["garde"] = fournies.copie(d)
    _now.clear()
    _now.update(d)
    keep()


def supprime(nom):
    """Oublie une disposition ; une disposition fournie, elle, redevient celle d'origine"""
    _saved.pop(nom, None)
    if nom == _nom[0]:
        _nom[0] = nom if nom in fournies.FOURNIES else fournies.STANDARD
        commit(dispo_colonnes.remet(_saved.get(_nom[0], {}).get("la") or fournies.garde(_saved, _nom[0])))
    else:
        keep()


def changee(nom):
    """A-t-on bougé quelque chose depuis l'enregistrement ?"""
    d, g = dispo_colonnes.note(_now) if nom == _nom[0] else _saved.get(nom, {}).get("la"), fournies.garde(_saved, nom)
    if not d:
        return False
    vus = [{**q, "arbre": _visible(q)} for q in (d, g)]  # sans Kease, sa place ne se voit pas : elle ne compte pas
    return dispo_colonnes.changees(d, g) or not fournies.pareilles(*vus)


# ---------------------------------------------------------------- suivre
def _devant():
    return {g: r.active_panel_category for g, r in _regions() if any(t[0] == r.active_panel_category for t in _now["G"].get(g, ()))}


def _visible(d=None):
    """L'arbre de la principale, sans Kease s'il n'est pas installé. d : une autre disposition que celle en cours"""
    n = (d or _now)["arbre"]
    return n if kease.there() or n is None else arbre.ote(n, "KEASE")


def _chez_nous():
    """La fenêtre principale montre-t-elle l'onglet Motion, entier ?"""
    w = floating.main()
    return units.at_space(w.workspace) and not w.screen.show_fullscreen


def _suit():
    """Les volets, puis les zones, puis les fenêtres, puis les onglets de devant"""
    if set(_now["plies"]) != set(_plies(_now)) or set(_now["plies"]) != _vu["plies"]:      # Blender se souvient d'un volet replié : une marque neuve l'oublie
        _vu["sel"], _vu["plies"] = f"{int(_vu['sel'] or 0) + 1}", set(_now["plies"])
    apply()
    for g, r in _regions():
        r.tag_redraw()
    w = floating.main()
    if not _chez_nous():
        _vu["ecran"] = None                             # on finira en revenant dans l'onglet Motion
        return
    zones.marque(w.screen)
    if _now["arbre"] is None:                           # une disposition de la 0.8 : ses tailles sont à l'écran, mais pas ses onglets, que Blender vient de perdre
        devant = dict(_now["devant"])
        _capte()
        _now["devant"] = devant
    if _now["arbre"] is None:
        complete(_now)
    ici = {**_vu["ici"], **_vues({"": w, **floating.nos()})}         # la compo et la timeline, telles qu'on les voyait ; une fenêtre qu'on vient de fermer par sa croix ne peut plus le dire
    for f in list(_now["fen"]):                         # d'abord ouvrir : une fenêtre neuve copie la zone qu'elle va montrer
        if f["id"] not in floating.nos():
            yield from floating.ouvre(f["id"], arbre.feuilles(f["a"])[0], f["r"])
    for nom in [n for n in floating.nos() if fenetre(_now, n) is None]:        # y compris celles d'un projet de la 0.8
        floating.ferme(nom)
        yield
    yield from zones.vers(w, _visible())
    for f in list(_now["fen"]):
        n = floating.nos().get(f["id"])
        if n:
            yield from floating.entiere(n)
            floating.place(n, f["r"])
            yield from zones.vers(n, f["a"])
            n.screen.name = floating.titre(n)
    for k, (n, e) in ici.items():
        la = ou(_now, k)
        if la is not None and la != n and (la == "" or la in floating.nos()):
            yield from zones.rend(floating.nos()[la] if la else w, k, e)
    _bar()
    yield from _onglets()
    _vu.update(ecran=_cle(w), taille=_taille(w), neuve=None, pose=zones.lit(w.screen, _visible()))
    redessine()


def _vues(F):
    """{zone: (fenêtre, état)} de la compo et de la timeline dans ces fenêtres"""
    return {k: (n, e) for n, q in F.items() if not q.screen.show_fullscreen for k, e in zones.releve(q).items()}


def redessine():
    """Tout, y compris la barre du haut, où se lit le nom de la disposition"""
    for w in bpy.context.window_manager.windows:
        for a in (*w.screen.areas, *getattr(w, "global_areas", ())):      # Blender 5.2 ne les donne pas
            a.tag_redraw()


def _onglets():
    """Met devant l'onglet que dit la disposition. Une zone neuve ne connaît ses onglets qu'une fois dessinée"""
    for _ in range(12):
        reste = False
        for g, r in _regions():
            t = _now["devant"].get(g)
            if t and r.active_panel_category != t:
                try:
                    r.active_panel_category = t
                    r.tag_redraw()
                except (TypeError, AttributeError):
                    r.tag_redraw()
                    reste = True
        if not reste:
            return
        yield .03


# ---------------------------------------------------------------- la veille
def _cle(w):
    return w.as_pointer(), w.screen.name, w.workspace.name


def _taille(w):
    return w.width, w.height, bpy.context.preferences.system.ui_scale


def _bar():
    """La barre d'outils du bon côté. En haut, c'est l'en-tête de la compo qui la dessine"""
    want = _now["bar"]
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas if units.at_space(w.workspace) else ():
            r = next((q for q in a.regions if q.type == "TOOLS"), None)
            if a.type != "VIEW_3D" or r is None:
                continue
            vue_tournee.settle(a, w.scene)
            sp, moved = a.spaces.active, w.screen.get("ak_barre", "LEFT")
            if want == moved and (want != "RIGHT" or r.alignment == want) and (want == "LEFT" or sp.show_region_toolbar == (want != "TOP")):
                continue
            if want != "TOP" and r.alignment != want:
                with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):
                    bpy.ops.screen.region_flip()
            sp.show_region_toolbar = want != "TOP"      # hors du bloc : avec la région prise dedans, Blender 5.3 sur Mac garde parfois l'ancien réglage
            w.screen["ak_barre"] = want


def _releve():
    """La disposition, avec ce que l'utilisateur a changé à la souris : bords tirés, zones réunies ou coupées, onglets, volets repliés, fenêtres déplacées. None si l'écran ne se lit pas"""
    w, d, u = floating.main(), copy.deepcopy(_now), bpy.context.preferences.system.ui_scale
    n = zones.lit(w.screen, _visible())
    if n is None:
        return None
    L = arbre.feuilles(n)
    if d["arbre"] is not None:
        for k in arbre.feuilles(d["arbre"]):            # une zone fermée par l'utilisateur, ou Kease désactivé : on retient où elle était
            if k not in L:
                d["souvenir"][k] = d["arbre"]
    if not _memes(d["arbre"], n) and not _memes(_vu["pose"], n):       # dans une fenêtre trop petite, les zones se serrent sans qu'on l'ait voulu : on garde les vraies tailles
        d["arbre"] = n
    x0, y0, x1, y1 = arbre.cadre(zones.boites(w.screen))
    d["boite"] = [round((x1 - x0) / u), round((y1 - y0) / u)]
    nos = floating.nos()
    for f in list(d["fen"]):
        q = nos.get(f["id"])
        if q is None:                                   # fenêtre fermée : ses volets rentrent chez eux
            for k in arbre.feuilles(f["a"]):
                rend(d, k) if k in d["retour"] else ouvre(d, k)
            continue
        if q.screen.show_fullscreen:                    # une de ses zones est agrandie : rien à y lire
            continue
        f["a"] = zones.lit(q.screen, f["a"]) or f["a"]
        f["r"] = fenetres_os.lieu(q, floating.titre(q)) or f["r"]
    d["devant"].update(_devant())
    d["plies"] = _plies(d)
    _vu["plies"] = set(d["plies"])
    return tidy(d)


def _capte():
    """Note ce que l'utilisateur a changé. Vrai si quelque chose a changé"""
    d = _releve()
    if d is None or d == _now:
        return False
    if d["G"] != _now["G"] or arbre.forme(_visible(d)) != arbre.forme(zones.lit(floating.main().screen, _visible(d))):
        commit(d)                                       # un groupe a disparu, une fenêtre détachée ou la compo a été fermée : l'écran suit
    else:
        _now.clear()
        _now.update(d)
    return True


def _memes(a, b):
    """Mêmes zones, mêmes tailles à deux points près : l'arrondi de Blender ne doit pas passer pour un geste"""
    if a is None or arbre.forme(a) != arbre.forme(b):
        return False
    return all(abs(s - t) < 2 for p, q in zip(arbre.noeuds(a), arbre.noeuds(b)) if not isinstance(p, str) for s, t in zip(p["t"], q["t"]))


def watch():
    """Deux fois par seconde. Une fenêtre ou un projet qui vient de s'ouvrir prend la disposition ; ensuite, c'est la disposition qui suit la fenêtre"""
    if not _now or etapes.occupe() or bpy.app.driver_namespace.get("ak_chantier"):       # disposition.py est en train de découper l'écran
        return
    w = floating.main()
    if w.screen.show_fullscreen:
        largeurs.suit()                                 # une colonne agrandie remplit la fenêtre
    if not _chez_nous() or units.gesture("NEMO_KIT_OT_"):
        return
    if _vu["ecran"] != _cle(w):
        _vu["ecran"] = _cle(w)
        etapes.fais(_suit)
        return
    t = _taille(w)
    if t != _vu["taille"]:                              # la fenêtre change de taille : on attend qu'elle ait fini, puis chaque colonne reprend sa largeur
        if t == _vu["neuve"]:
            etapes.fais(_suit)
        _vu["neuve"] = t
        return
    _bar()
    largeurs.suit()
    if _capte():
        _vu["ecrit"] = False
    elif not _vu["ecrit"]:                              # plus rien ne bouge : c'est le moment d'écrire
        keep()
    if not etapes.occupe():
        _vu["ici"] = _vues(floating.nos())


def _elargit():
    """Pendant qu'on tire un bord"""
    largeurs.suit()


def _oublie():
    _vu.update(ecran=None, taille=None, neuve=None, ici={})


# ---------------------------------------------------------------- ouvrir, fermer, montrer
def montre(k):
    """Ouvre un volet, où qu'il soit rangé, et met son onglet devant"""
    d = a_jour()
    if k in d["hidden"]:
        ramene(d, k)
        d = tidy(d)
    q = find(d, k)
    if q is None:
        return
    if ou(d, q[0]) is None:
        ouvre(d, q[0])
    if k in d["plies"]:
        d["plies"].remove(k)
    commit(d, k)


def montre_zone(k, on=True):
    """Ouvre ou ferme une zone entière"""
    d = a_jour()
    if k in arbre.feuilles(d["arbre"]) if on else ou(d, k) is None:
        return
    ouvre(d, k) if on else ferme(d, k)
    commit(d)


def mode_edit(on):
    """On entre dans Edit, ou on en sort : la colonne qui ne tient que ses volets s'ouvre, ou se ferme"""
    dispositions.absents.clear()
    dispositions.absents.update(() if on else dispositions.EDIT)
    if not _now:
        return
    d = a_jour()
    seuls = [g for g, L in d["G"].items() if L and all(k in dispositions.EDIT for t in L for k in t[1])]
    for g in seuls:
        if on:
            ouvre(d, g)
    if seuls:
        commit(d)


def en_vue(k):
    """Ce volet est-il sous les yeux : sa zone ouverte, son onglet devant ?"""
    q = find(_now, k)
    return bool(q) and ou(_now, q[0]) is not None and nomme(q[0]) == q[1][0]


def button(l, context):
    """Dans une fenêtre détachée : remettre ce groupe à sa place"""
    g = panes.side(context)
    if context.window and context.window.parent and g in _now.get("retour", ()):
        o = l.operator("nemo_kit.pane", text="", icon="FULLSCREEN_EXIT", emboss=False)
        o.pane, o.do = g, "DOCK"
        return True
    return False


# ---------------------------------------------------------------- inscription
def _collect():
    """Tous les volets de nos colonnes, dans leur ordre d'origine"""
    L = []
    for c in bpy.types.Panel.__subclasses__():
        L += [c, *c.__subclasses__()]
    known = [k for q in START.values() for _n, v in q for k in v]
    mine = {c.__name__: c for c in L if c.__module__.startswith(__package__ + ".") and c.is_registered and c.bl_space_type == "NLA_EDITOR" and c.bl_region_type == "UI"}
    _class.clear()
    _class.update({k: mine[k] for k in [*[k for k in known if k in mine], *[k for k in mine if k not in known]]})
    _born.clear()
    for k, c in _class.items():
        _born[k] = {"bl_category": c.bl_category, "bl_options": getattr(c, "bl_options", None), "own": {a: vars(c)[a] for a in ("bl_idname", "bl_category", "bl_order", "bl_options") if a in vars(c)}}
    noms.clear()
    noms.update({k: c.bl_label for k, c in _class.items()})
    fermes[:] = [k for k, b in _born.items() if "DEFAULT_CLOSED" in (b["bl_options"] or ())]
    origine.clear()
    origine.update({k: b["bl_category"] for k, b in _born.items()})
    onglets_icones.pose([("", [origine[k], [k]]) for k in _class], _class, origine)


def _start():
    f = _relit()
    _saved.clear()
    try:
        _nom[0], D = fournies.classeur(f)
        _saved.update(D)
        d = D.get(_nom[0], {}).get("la") or fournies.garde(D, _nom[0])
    except (TypeError, IndexError, KeyError, AttributeError, ValueError):       # fichier abîmé : la disposition d'origine
        _saved.clear()
        _nom[0], d = fournies.STANDARD, {}
    if not f:
        d = {**tidy({}), "arbre": None}                 # première fois : la fenêtre de l'utilisateur est la sienne, on la lit
    commit(d, save=False)


def register():
    _collect()
    _now.clear()
    _now.update(tidy({}))
    _where.clear()
    _where.update(_places(_now))
    _done[0], _vu["sel"], _vu["plies"] = "", "", set(fermes)
    panes.lieu[:] = [home, reveal]
    panes.veille.append(watch)
    panes.ouvert.append(_oublie)
    panes.edit.append(mode_edit)
    panes.elargit.append(_elargit)
    floating.boutons.append(button)
    floating.titres.insert(0, nomme)
    if bpy.app.background:
        _range()
    else:                                               # après un dessin : « Recharger les scripts » laisse à l'écran des boutons d'opérateurs déjà effacés, et désinscrire un volet les relit (Blender se fermait)
        etapes.fais(_puis_range)
        _start()


def _puis_range():
    yield                                               # le temps d'un dessin
    _range()


def _range():
    """Blender montre les onglets dans l'ordre où les volets sont inscrits : celui de la disposition, pas celui des fichiers du kit"""
    for c in _class.values():
        bpy.utils.unregister_class(c)
    for c in _class.values():
        bpy.utils.register_class(c)


def unregister():
    panes.lieu.clear()
    panes.veille.remove(watch)
    panes.ouvert.remove(_oublie)
    panes.edit.remove(mode_edit)
    panes.elargit.remove(_elargit)
    floating.boutons.remove(button)
    floating.titres.remove(nomme)
    if _done[0]:
        for c in _class.values():
            bpy.utils.unregister_class(c)
        _restore()
        for c in _class.values():
            bpy.utils.register_class(c)
        _done[0] = ""
