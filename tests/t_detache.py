"""La compo et la timeline tirées hors de la fenêtre, puis reprises et redéposées ailleurs : toujours utilisables, jamais perdues. La croix, plusieurs fenêtres, une zone agrandie dans sa fenêtre, Cmd+Z, un projet rouvert"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *; from bl_ext.user_default.nemo_kit import finder, tl_gestes, viewer
import bpy
fin = [calme(), *att]
def F1(k): return F.floating(k)                                # la fenêtre détachée qui montre cette zone
def ou(k): return DI.ou(D._now, k)
def e(w, x, y, t="MOUSEMOVE", v_="NOTHING", **m): simule(w, type=t, value=v_, x=int(x), y=int(y), **m)
def tete(k, w): a = Zo(k, w); r = next(r for r in a.regions if r.type == "HEADER"); return r.x + 3, r.y + r.height / 2       # sur les points
def tirer(k, vers, dehors=False, photo=None, ech=False):
    """Prendre la compo ou la timeline par les points de son en-tête, dans la fenêtre où elle est, jusqu'à un point de la principale (hors de la fenêtre de départ, donc)"""
    def f():
        w = F1(k) or W(); m = W(); x, y = tete(k, w); X, Y = vers(); X, Y = X + m.x - w.x, Y + m.y - w.y; z = {"oskey": True} if dehors else {}
        return [lambda: (e(w, x + 30, y), e(w, x, y)), lambda: e(w, x, y, "LEFTMOUSE", "PRESS"), *[lambda q=q: e(w, x + (X - x) * q / 4, y + (Y - y) * q / 4, **z) for q in range(1, 5)], rien, lambda: e(w, X, Y, **z), rien,
                lambda: R.update(texte=DG.vise.get("texte"), ou=DG.vise.get("ou"))] + ([rien, rien, lambda: e(w, X, Y, **z), rien, rien, shot(photo)] if photo else []) + ([lambda: e(w, X, Y, "ESC", "PRESS")] if ech else []) + [lambda: e(w, X, Y, "LEFTMOUSE", "RELEASE", **z), rien]
    return geste(f)
def photo(n, k):
    def f():
        w = F1(k)
        with bpy.context.temp_override(window=w):
            for _ in range(2): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2); bpy.ops.screen.screenshot(filepath=OUT + "/" + n + ".png")
    return f
def debut():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.ed.undo_push(message="un"); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); bpy.ops.ed.undo_push(message="deux")
def tout(): return sorted([k for _g, t in DI.tabs(D._now) for k in t[1]] + D._now["hidden"]) == sorted(D._class) and all(ou(k) is not None for k in ("VIEW", "TIME"))
def vues():
    """Ce que montrent la compo et la timeline : zoom, cadrage, réglages"""
    out = {}
    for k in ("VIEW", "TIME"):
        w = F1(k) or W(); a = Zo(k, w); sp = a.spaces.active
        out[k] = (sp.region_3d.view_perspective, sp.shading.type, sp.overlay.show_overlays, sp.show_gizmo) if k == "VIEW" else (sp.mode, a.type, *(round(v) for v in next(r for r in a.regions if r.type == "WINDOW").view2d.region_to_view(0, 0)[:1]), next(r.alignment for r in a.regions if r.type == "HEADER"))
    return out
def region(k, t="WINDOW"): w = F1(k) or W(); a = Zo(k, w); r = next(r for r in a.regions if r.type == t); return w, a, r
def tape(k, touche_, **m):
    def f(): w, a, r = region(k); x, y = r.x + r.width / 2, r.y + r.height / 3; e(w, x, y); e(w, x, y, touche_, "PRESS", **m); e(w, x, y, touche_, "RELEASE", **m)
    return f
def clic_ligne(nom):
    def f():
        w, a, r = region("TIME", "CHANNELS")
        with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r): rows = T.rows(bpy.context, r)[0]
        y0, y1 = next((q[2], q[3]) for q in rows if q[1].name == nom); x, y = r.x + T.px(150), r.y + (y0 + y1) / 2; e(w, x, y); e(w, x, y, "LEFTMOUSE", "PRESS"); e(w, x, y, "LEFTMOUSE", "RELEASE")
    return f
def sel(): return {o.name for o in W().view_layer.objects if o.select_get()}
def cherche(): w, a, r = region("TIME"); i = next(i for i, c in enumerate(finder.CMDS) if c[2] == "nemo_kit.snap"); R["snap"] = viewer.canvas is not None; \
    exec("with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r): finder.run(bpy.context, finder.CMDS[i])", {**globals(), **locals()})
def veille(f=lambda d: [(q["id"], AR.feuilles(q["a"])) for q in d["fen"]]):
    """Ce que voit la surveillance des fenêtres, pour comprendre un échec sur une machine lointaine"""
    d = D._releve(); return {"fenêtres": [(w.width, w.height, F.titre(w), F.pane(w)) for w in bpy.context.window_manager.windows], "nos": list(F.nos()), "occupé": etapes.occupe(), "chez nous": D._chez_nous(), "même écran": D._vu["ecran"] == D._cle(F.main()), "taille": (D._vu["taille"], D._vu["neuve"], D._taille(F.main())), "noté": f(D._now), "relevé": d and f(d), "dit": list(panes._dits)}
def memes(a, b): return a.keys() == b.keys() and all(abs(x - y) < 4 for k in a for x, y in zip(a[k], b[k]))      # Blender arrondit les bords à un ou deux points près
def croix(k):
    def f():
        with bpy.context.temp_override(window=F1(k)): bpy.ops.wm.window_close()
    return f
def sauve(): p = OUT + "/detache.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
def joue(): return W().screen.is_animation_playing
def nb(): return len(S().objects)
Q = [calme(), esc, lambda: [D.supprime(n) for n in list(D._saved)], *fin, debut, *att, lambda: R.update(v=vues(), b=boites()),
     # la timeline
     tirer("TIME", lambda: dans("VIEW"), dehors=True, photo="z_time_dehors"), *fin, *att, v("timeline tirée avec Cmd : dans sa fenêtre, plus dans la principale", lambda: (F1("TIME") and Zo("TIME") is None and tout(), (R["texte"], forme(), D._now["fen"]))), v("sa vue n'a pas bougé", lambda: (vues() == R["v"], (vues(), R["v"]))), shot("sans_timeline"), photo("timeline_seule", "TIME"),
     clic_ligne("Rectangle"), *att, v("clic sur une ligne : le calque est choisi", lambda: (sel() == {"Rectangle"}, sel())), tape("TIME", "P"), *att, v("P montre la position", lambda: (any("location" in q for q in T.shown(O("Rectangle"))), T.shown(O("Rectangle")))),
     tape("TIME", "SPACE"), *att, v("Espace : lecture", joue), tape("TIME", "SPACE"), *att, v("Espace : arrêt", lambda: not joue()),
     lambda: R.update(n=nb()), tape("TIME", "D", oskey=True), *att, v("Cmd+D duplique le calque", lambda: (nb() == R["n"] + 1, nb())), tape("TIME", "Z", oskey=True), *att, v("Cmd+Z le retire, la fenêtre reste", lambda: (nb() == R["n"] and F1("TIME") is not None and tout(), nb())),
     tape("TIME", "F3", shift=True), *att, v("Maj+F3 : le graphe", lambda: (S().ak_graph,)), photo("graphe_seul", "TIME"), tape("TIME", "F3", shift=True), *att, v("et retour", lambda: (not S().ak_graph,)),
     # la compo, depuis la principale, reste utilisable sans timeline à côté
     tape("VIEW", "SPACE"), *att, v("Espace dans la compo : lecture", joue), tape("VIEW", "SPACE"), *att,
     # agrandir dans la fenêtre détachée
     tape("TIME", "ACCENT_GRAVE"), *att, *att, *att, *att, *att, v("agrandir la timeline dans sa fenêtre ne la perd pas", lambda: (F1("TIME") is not None and Zo("TIME") is None and tout() and len(F.nos()) == 1, (list(F.nos()), D._now["fen"], forme()))), tape("TIME", "ACCENT_GRAVE"), *att, *att, *fin,
     # la reprendre
     tirer("TIME", lambda: dans("R", .5, .1), photo="z_time_echap", ech=True), *fin, v("Échap : elle reste dans sa fenêtre", lambda: (F1("TIME") is not None, (R["texte"], R["ou"]))),
     tirer("TIME", lambda: dans("VIEW", .5, .93), photo="z_time_retour"), *fin, *att, v("reprise et posée au-dessus de la compo : la fenêtre se ferme", lambda: (not F.nos() and Zo("TIME").y > Zo("VIEW").y and Zo("TIME").x == Zo("VIEW").x and tout(), (R["texte"], forme()))), v("sa vue n'a toujours pas bougé", lambda: (vues()["TIME"][:2] == R["v"]["TIME"][:2] and vues()["VIEW"] == R["v"]["VIEW"], vues())), shot("timeline_reposee"),
     fais("layout", do="RESET"), *fin, *att, v("revenir : tout pareil", lambda: (memes(boites(), R["b"]) and vues() == R["v"], (boites(), R["b"], vues()))),
     # la compo
     tirer("VIEW", lambda: dans("TIME"), dehors=True, photo="z_compo_dehors"), *fin, *att, v("compo tirée avec Cmd : dans sa fenêtre", lambda: (F1("VIEW") and Zo("VIEW") is None and tout(), (forme(), D._now["fen"]))), v("elle garde ses réglages", lambda: (vues()["VIEW"] == R["v"]["VIEW"], vues()["VIEW"])), shot("sans_compo"), photo("compo_seule", "VIEW"),
     tape("VIEW", "G"), *att, tape("VIEW", "V"), *att, tape("VIEW", "SPACE"), *att, v("Espace dans la compo détachée : lecture", joue), tape("VIEW", "SPACE"), *att,
     cherche, *att, v("une commande cherchée depuis la timeline s'exécute dans la compo", lambda: (not skin._error, skin._error)),
     lambda: R.update(n=nb()), tape("VIEW", "D", oskey=True), *att, v("Cmd+D dans la compo détachée", lambda: (nb() == R["n"] + 1, nb())), tape("VIEW", "Z", oskey=True), *att, v("Cmd+Z aussi", lambda: (nb() == R["n"] and F1("VIEW") is not None, nb())),
     # deux fenêtres, puis la croix
     fais("pane", pane="TIME", do="FLOAT"), *fin, *att, v("les deux détachées : deux fenêtres, les volets restent", lambda: (len(F.nos()) == 2 and Zo("VIEW") is None and Zo("TIME") is None and tout(), (forme(), D._now["fen"]))), shot("sans_rien"), lambda: R.update(c={k: OS_.lieu(w, F.titre(w)) for k, w in F.nos().items()}), sauve, *fin, *fin, *fin,
     v("projet rouvert : les deux fenêtres, à leur place", lambda: ({k: OS_.lieu(w, F.titre(w)) for k, w in F.nos().items()} == R["c"] and len(bpy.context.window_manager.windows) == 3 and tout(), (R["c"], {k: OS_.lieu(w, F.titre(w)) for k, w in F.nos().items()}))),
     croix("TIME"), *att, *att, *att, *att, *fin, v("la croix de la timeline : elle revient à sa place, en bas", lambda: (Zo("TIME") and tout() and len(F.nos()) == 1 and all(Zo("TIME").y <= a.y for a in W().screen.areas), (forme(), veille()))),
     croix("VIEW"), *att, *att, *att, *att, *fin, v("la croix de la compo : tout est comme au début", lambda: (not F.nos() and pareil() and AR.forme(D._now["arbre"]) == AR.forme(D.fournies.garde(D._saved, "@standard")["arbre"]), forme())), v("et elle garde ses réglages", lambda: (vues()["VIEW"] == R["v"]["VIEW"], vues())), shot("fin"),
     # la compo dans la fenêtre de la timeline, et l'échange d'une fenêtre à l'autre
     fais("pane", pane="VIEW", do="FLOAT"), *fin, *att, tirer("VIEW", lambda: dans("TIME", .5, .5), photo="z_echange"), *fin, *att, v("la compo lâchée au milieu de la timeline : elles s'échangent", lambda: (Zo("VIEW") and F1("TIME") and tout(), (R["texte"], forme(), D._now["fen"]))),
     fais("layout", do="RESET"), *fin, v("à la fin, tout est en place", lambda: (tout() and pareil() and not F.nos(), forme())), v("dessin sans erreur", lambda: (not skin._error, skin._error))]
deroule(Q, .07)
