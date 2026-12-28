"""Les parcours guidés dans les cas tordus. PARTIE = 1 : quitter en route, tout annuler, enregistrer, changer de compo ; 2 : volet fermé, volet détaché, taille de l'interface, liste défilée ; 3 : menus et coches, en français ou en anglais"""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
from parcours_aide import *
P_ = os.environ.get("PARTIE", "1")
Q = []; pas = lambda *F: Q.extend(F)
def lecon(n): return [lambda: ouvre_(n), quand(lambda: r() and r().phase == "STEP" and r().base is not None and r().still, 2, 80)]
def ouvre_(n):
    with bpy.context.temp_override(window=W()): bpy.ops.nemo_kit.parcours(name=n)
def ordre(o): return [lambda: r() and r().obey(o), quand(lambda: r() is None or r().phase == "STEP" and r().base is not None and r().still, 2, 80)]
def bouton(k): return [lambda: clic(*[(b[0] + b[2]) / 2 if n == 0 else (b[1] + b[3]) / 2 for b in [r().buttons[k]] for n in (0, 1)])]
fini = quand(lambda: r() is None, 1, 80)
def intact(n): return [rien, rien, lambda: ok(n + " : leçon fermée", r() is None and not P._handles and not P.lessons() and not bpy.app.timers.is_registered(P._beat)), lambda: ok(n + " : projet comme avant", not ecarts(avant, empreinte()), str(ecarts(avant, empreinte()))[:700])]
def dedans(n):
    q, w = r(), W(); b = q.bubble if q else (0, 0, 0, 0)
    ok(n + " : bulle dans la fenêtre", q and b[0] >= 0 and b[1] >= 0 and b[2] <= w.width and b[3] <= w.height, b)
    ok(n + " : cadre à côté de la bulle", q and q.rects and not q.away and all(b[2] <= x0 or b[0] >= x1 or b[3] <= y0 or b[1] >= y1 for x0, y0, x1, y1 in q.rects), (b, q and q.rects, q and q.away))
def annule():
    with vue(): bpy.ops.ed.undo()

if P_ == "1":
    F = os.path.join(OUT, "travail.blend")
    # quitter à chaque endroit
    pas(travail, rien, rien, note, *lecon("cles"), *ordre("SKIP"), *ordre("SKIP"), *ordre("SKIP"), lambda: ok("Passer avance de trois étapes", r() and r().i == 3, r() and r().i), *ordre("BACK"), lambda: ok("Précédent recule", r() and r().i == 2, r() and r().i), *bouton("QUIT"), fini, *intact("Quitter au milieu"))
    pas(*lecon("formes"), *ordre("SKIP"), *ordre("SKIP"), lambda: touche("ESC"), fini, *intact("Échap"))
    # plus d'annulations que la leçon n'en contient
    pas(*lecon("cles"), *cl(), rien, rien, *sum([[lambda: touche("Z", **CLE), rien] for _ in range(9)], []), quand(lambda: r() and r().phase == "STEP" and P.lessons(), 2, 40),
        lambda: ok("neuf annulations : la leçon tient", r() is not None and len(P.lessons()) == 1, (r() and r().phase, P.lessons())), lambda: r() and r().obey("QUIT"), fini, *intact("Après neuf annulations"))
    # l'annulation de la personne reprend où elle en était
    ici = {}
    def deplace():
        ici["y"] = O("Mon rond").location.y; O("Mon rond").location.y += 1
        with vue(): bpy.ops.ed.undo_push(message="Déplacer")
    def remonte():
        for n in range(4):
            annule()
            if abs(O("Mon rond").location.y - ici["y"]) < 1e-4: ici["n"] = n + 1; return
    pas(deplace, note, *lecon("cles"), *ordre("QUIT"), fini, *intact("Après un déplacement"), remonte, rien, lambda: ok("Annuler retrouve le geste d'avant la leçon", 1 <= ici.get("n", 9) <= 3 and not P.lessons(), ici))
    # enregistrer pendant une leçon
    pas(note, *lecon("cles"), lambda: bpy.ops.wm.save_as_mainfile(filepath=F), fini, rien, rien, lambda: ok("enregistrer arrête la leçon", r() is None and not P.lessons()),
        lambda: (lambda L: ok("le fichier n'a pas la compo d'exemple", L and not [q for q in L if "Exemple" in q or "Example" in q], L))(lit(F)))
    def lit(f):
        import shutil; shutil.copy(f, f + "2.blend"); f += "2.blend"        # le fichier ouvert ne se relit pas
        with bpy.data.libraries.load(f) as (a, b): return list(a.scenes)
    # une autre compo affichée
    pas(note, *lecon("vue"), lambda: setattr(W(), "scene", bpy.data.scenes[avant["compo"][0]]), fini, *intact("Autre compo affichée"))
elif P_ == "2":
    def volet(k, do):
        with vue(): bpy.ops.nemo_kit.pane(pane=k, do=do)
    U = bpy.context.preferences.system
    pas(travail, rien, rien, *lecon("effet"), lambda: dedans("volet ouvert"), shot("volet"))
    def ferme():
        for a in [a for a in W().screen.areas if a.type == "NLA_EDITOR" and a.x > W().width / 2]:
            with bpy.context.temp_override(window=W(), area=a): bpy.ops.screen.area_close()
    pas(ferme, rien, rien, rien, rien, lambda: ok("volet fermé : la bulle le dit", r() and r().away, r() and r().away), shot("volet_ferme"), lambda: ok("et propose de l'ouvrir", r() and "SHOW" in r().buttons, r() and list(r().buttons)),
        *bouton("SHOW"), *[rien] * 8, quand(lambda: r() and not r().away and r().still, 3, 60), lambda: dedans("volet rouvert"), shot("volet_rouvert"), *ordre("QUIT"))
    # taille de l'interface, et pan de fenêtre plus petit
    pas(*lecon("cles"), lambda: setattr(U.view, "ui_scale", 1.3) if hasattr(U, "view") else setattr(bpy.context.preferences.view, "ui_scale", 1.3), *[rien] * 5, quand(lambda: r() and r().still, 2, 40), lambda: dedans("interface à 130 %"), shot("grand"),
        *cl(), rien, quand(lambda: r() and r().i == 1 and r().still, 2, 40), lambda: ok("interface à 130 % : le geste compte", r() and r().i == 1, r() and r().i), lambda: setattr(bpy.context.preferences.view, "ui_scale", 1), *[rien] * 4)
    def bord():
        a = A("DOPESHEET_EDITOR"); return tire(a.x + a.width // 3, a.y + a.height, 0, 140)
    pas(geste(bord), *[rien] * 5, quand(lambda: r() and r().still, 2, 40), lambda: dedans("timeline plus haute"), shot("haute"), *ordre("QUIT"))
    # la ligne visée défile hors de la liste
    def foule():
        for n in range(24): at.shape(f"Rond {n:02d}", "ELLIPSE", 60, (100 + n * 20, 200), at.SKY)
        T.redraw()
    pas(*lecon("cles"), foule, *[rien] * 5, lambda: ok("ligne hors de la liste : la bulle le dit", r() and r().away and r().away[1], r() and (r().away, r().rects)), shot("defile"),
        *bouton("SHOW"), *[rien] * 4, quand(lambda: r() and not r().away and r().still, 2, 40), lambda: dedans("ligne montrée"), *[rien] * 8, lambda: ok("ligne montrée : la liste a défilé et tient", S().ak_defile > 0 and r() and not r().away and r().rects, (S().ak_defile, r() and r().rects)), shot("defile_montre"), rien, shot("defile_montre"), *ordre("QUIT"))
    # la timeline détachée dans sa propre fenêtre
    pas(*lecon("cles"), lambda: volet("TIME", "FLOAT"), *[rien] * 10, quand(lambda: r() and r().still, 2, 40), lambda: ok("timeline détachée : la leçon tient", r() is not None and (r().rects or r().away), r() and (r().away, r().rects)), shot("detache"),
        lambda: r() and r().obey("QUIT"), fini, lambda: ok("timeline détachée : la leçon se ferme", r() is None and not P.lessons()))
else:
    from bl_ext.user_default.nemo_kit.parcours_lecons import THEMES
    from bl_ext.user_default.nemo_kit import langue
    EN = bool(os.environ.get("AK_EN"))
    pas(travail, rien, rien, note, lambda: ok("sept sujets", len(THEMES) == 7 and all(hasattr(bpy.types, f"AK_MT_parcours_{n}") for n in range(7))), lambda: ok("leçons de 4 à 8 étapes", all(4 <= len(c.steps) <= 8 for c in COURSES.values()), {c.name: len(c.steps) for c in COURSES.values()}),
        lambda: ok("chaque leçon est dans un seul menu", sorted(c.name for _t, L in THEMES for c in L) == sorted(COURSES)), lambda: ok("titres dans la langue", (COURSES["cles"].title, THEMES[0][0]) == (("First keyframes", "First steps") if EN else ("Premières clés", "Premiers pas")), (COURSES["cles"].title, THEMES[0][0])))
    if EN:
        import re
        pas(lambda: ok("plus un mot de français", not [t for c in COURSES.values() for q in c.steps for t in (c.title, c.tip, c.end, q.title, q.text) if re.search(r"[éèêàùçœ]|\b(le|la|les|une|des|sur|dans|avec|pour)\b", t or "")], [t for c in COURSES.values() for q in c.steps for t in (c.title, c.tip, c.end, q.title, q.text) if re.search(r"[éèêàùçœ]|\b(le|la|les|une|des|sur|dans|avec|pour)\b", t or "")]))
    def menu(n):
        def f():
            with vue(): bpy.ops.wm.call_menu(name=n)
        return f
    pas(lambda: P.tick("cles"), rien, lambda: ev(900, 700), menu("AK_MT_help"), rien, rien, shot("aide"), lambda: touche("ESC"), rien, menu("AK_MT_parcours"), rien, rien, shot("parcours"), lambda: touche("ESC"), rien, menu("AK_MT_parcours_1"), rien, rien, shot("timeline"), lambda: touche("ESC"), rien)
    pas(lambda: ok("coche gardée", "cles" in P.finished()), lambda: bpy.ops.nemo_kit.parcours_reset(), lambda: ok("coches effacées", not P.finished()), *intact("Menus"))
    # sans leçon : rien ne tourne, rien ne se dessine
    pas(lambda: ok("au repos, rien ne tourne", P.now_on is None and not P._handles and not bpy.app.timers.is_registered(P._beat)))
    # changer de leçon en cours de route
    pas(*lecon("cles"), lambda: ouvre_("vue"), quand(lambda: r() and r().course.name == "vue" and r().phase == "STEP" and r().still, 2, 120), lambda: ok("une autre leçon prend la place", r() and r().course.name == "vue" and len(P.lessons()) == 1), *ordre("QUIT"), fini, *intact("Deux leçons de suite"))
    pas(*lecon("texte"), *sum([ordre("SKIP") for _ in COURSES["texte"].steps], []), lambda: ok("la carte de fin propose la suite", r() and r().ended and "NEXT" in r().buttons, r() and list(r().buttons)), shot("fin"), *(bouton("NEXT")), quand(lambda: r() and r().course.name == COURSES["texte"].next and r().phase == "STEP" and r().still, 2, 120),
        lambda: ok("Leçon suivante l'ouvre", r() and r().course.name == COURSES["texte"].next, r() and r().course.name), *ordre("QUIT"), fini, *intact("Leçon suivante"))
deroule(Q)
