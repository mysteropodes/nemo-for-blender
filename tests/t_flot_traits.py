"""Barre flottante : traits en miroir, mandala, ligne en perspective, règle courbe, prédictif, plusieurs images, ombre et pot, grille, filtre, feuilleter"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
W_, H_ = 1920, 1080
def mets(**k): return lambda: [setattr(F(), a, v) for a, v in k.items()]
def eteint(): [setattr(F(), a, False) for a in ("persp", "sym", "curve", "predict", "multi", "shadow")]
def vide():
    """Un bouton manqué laisse la forme à l'outil de Blender, qui reste ouvert : lui ôter ses traits le ferait planter. Le contrôle suivant dira ce qui manque"""
    if any(o.bl_idname.startswith("GREASE_PENCIL_OT_primitive") for o in bpy.context.window.modal_operators): return
    d = dr()
    if d and len(d.strokes): d.remove_strokes(indices=list(range(len(d.strokes))))
    anim2d.touch(bpy.context.object)
onde = [(300 + 40 * i, 400 + 90 * math.sin(i / 1.6)) for i in range(12)]
rond = [(1300 + 180 * math.cos(t), 500 + 150 * math.sin(t)) for t in (i * math.pi / 9 for i in range(19))]
def image(k): return lambda: S().frame_set(k)
def cle(k):
    def f():
        S().frame_set(k)
        with vue(): bpy.ops.nemo_kit.frames(do="BLANK")
    return f
def cases(a, b):
    def f():
        from bl_ext.user_default.nemo_kit import cells, cases
        cases.span = [{bpy.context.object.name}, a, b]; S().frame_set(a)
    return f
def tourne(s, _d=None): M["feuilles"].append(s.frame_current)
def guette(): M["feuilles"] = []; bpy.app.handlers.frame_change_post.append(tourne)
def suite(): L = M["feuilles"]; return set(L) == {0, 4, 8} and L[:5] == [4, 8, 4, 0, 4] and L[-1] == S().frame_current == 0
def compte(k): return len(bucket.shown(lay(), k).strokes)
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, loin, rien, lambda: fb.put(bpy.context, "size", 14), lambda: setattr(fb.brush(bpy.context), "color", (1, .45, .1)),
     bouton("sym"), *PAUSE, loin, rien, trace(onde), *PAUSE,
     dit("deux traits pour un geste", lambda: n() == 2, n), dit("le second est le miroir du premier", lambda: np.allclose(px(1)[:, 0], W_ - px(0)[:, 0], atol=.5) and np.allclose(px(1)[:, 1], px(0)[:, 1], atol=.5)), shot("miroir"),
     annule, *PAUSE, dit("un seul Cmd+Z retire les deux", lambda: n() == 0, n),
     mets(extend=False), g((700, 300), (1300, 360)), *PAUSE, dit("sans Prolonger : le trait s'arrête à l'axe", lambda: n() == 2 and abs(px(0)[-1][0] - 960) < 1, lambda: (n(), px(0)[-1])), vide, mets(extend=True),
     survole("sym"), *PAUSE, sur("pick", "f.smode", "RADIAL"), *PAUSE, lambda: clic(*reglage("add", "f.sectors", 1)), *PAUSE, lambda: clic(*reglage("add", "f.sectors", 1)), *PAUSE, shot("mandala_reglages"), loin, rien,
     trace([(1000, 520), (1080, 440), (1180, 420), (1240, 480), (1200, 540)]), *PAUSE, dit("mandala de 8 secteurs", lambda: n() == 8, n), shot("mandala"), vide, eteint,
     outil("G_LINE"), *PAUSE, loin, rien, bouton("persp"), *PAUSE, loin, rien, g((400, 200), (700, 395)), *PAUSE,
     dit("la Ligne s'accroche à la fuite", lambda: n() == 1 and abs((lambda a, b: a[0] * b[1] - a[1] * b[0])(px(0)[-1] - px(0)[0], np.array((960, 540)) - px(0)[0])) / 660 < 1, lambda: (n(), px(0)[-1] if n() else "")), shot("ligne"), vide, eteint,
     outil("BRUSH"), *PAUSE, loin, rien, bouton("curve"), *PAUSE, mets(ckind="ELLIPSE"), loin, rien, trace([(1590, 670), (1500, 760), (1200, 880), (960, 925), (700, 880)]), *PAUSE,
     dit("le trait suit la règle", lambda: n() == 1 and np.abs(np.hypot((px(0)[:, 0] - 960) / 672, (px(0)[:, 1] - 540) / 378) - 1).max() < .02, lambda: (n(), len(px(0)))), g((900, 500), (1000, 600)), *PAUSE,
     dit("loin de la règle : libre", lambda: n() == 2 and np.allclose(px(1)[-1], (1000, 600), atol=8), lambda: px(1)[-1]), shot("regle"), vide, eteint,
     bouton("predict"), *PAUSE, loin, rien, trace(rond), *PAUSE, dit("un rond tremblé devient une ellipse", lambda: n() == 1 and dr().strokes[0].cyclic and len(px(0)) == 64, lambda: (n(), len(px(0)))), shot("predictif"), annule, *PAUSE, vide, eteint,
     cle(4), *PAUSE, cle(8), *PAUSE, cases(0, 8), *PAUSE, bouton("multi"), *PAUSE, loin, rien, trace(onde), *PAUSE, dit("le trait est sur les trois dessins", lambda: [compte(k) for k in (0, 4, 8)] == [1, 1, 1], lambda: [compte(k) for k in (0, 4, 8)]), shot("plusieurs"),
     annule, *PAUSE, dit("un Cmd+Z les retire tous", lambda: [compte(k) for k in (0, 4, 8)] == [0, 0, 0], lambda: [compte(k) for k in (0, 4, 8)]), eteint, image(0),
     trace([(700, 300), (1200, 300), (1200, 800), (700, 800), (700, 300)]), *PAUSE, bouton("shadow"), *PAUSE, survole("shadow"), *PAUSE, sur("pick", "f.tint", 4), *PAUSE, loin, rien, trace([(960, 280), (900, 450), (990, 620), (940, 830)]), *PAUSE,
     dit("trait d'ombre posé", lambda: st.shades(dr()) == [(1, 4)], lambda: (n(), st.shades(dr()))), shot("ombre"), outil("BUCKET"), *PAUSE, lambda: setattr(fb.brush(bpy.context), "color", (.1, .3, .9)), lambda: clic(*ecr(1100, 500)), *PAUSE, *PAUSE,
     dit("le pot s'arrête au trait d'ombre", lambda: len(bucket.groups(dr())) == 1 and px(next(iter(bucket.groups(dr()).values()))[0])[:, 0].min() > 860, lambda: (len(bucket.groups(dr())), n())), shot("ombre_pot"),
     survole("grid"), *PAUSE, bouton("grid"), *PAUSE, lambda: clic(*reglage("add", "f.step", -1)), *PAUSE, dit("grille et son pas", lambda: S().ak_grid and F().step == 90, lambda: F().step), bouton("look"), quand(lambda: F().look != "NONE", 3, 20), rien, rien, rien, shot("dessin_perdu"), *[rien] * 6, shot("grille_valeurs"), dit("filtre : l'aplat bleu passe en gris, la barre reste", lambda: gris(pixel("grille_valeurs", *ecr(1100, 515))) and pixel("grille_valeurs", *(v - 10 for v in zone("tile", "grid")))[2] > .7, lambda: (pixel("grille_valeurs", *ecr(1100, 515)), pixel("grille_valeurs", *(v - 10 for v in zone("tile", "grid"))))), bouton("look"), bouton("grid"), *PAUSE,
     # chaque feuille posée est notée : regarder de temps en temps tombait, sur une machine lente, toujours sur la même
     cle(4), *PAUSE, image(0), outil("BRUSH"), *PAUSE, eteint, lambda: ev(*zone("tile", "flip")), lambda: (guette(), ev(*zone("tile", "flip"), "LEFTMOUSE", "PRESS")), *[rien] * 6, quand(lambda: len(M["feuilles"]) >= 5, 1, 60),
     lambda: ev(*zone("tile", "flip"), "LEFTMOUSE", "RELEASE"), rien, quand(lambda: S().frame_current == 0, 3, 20), lambda: bpy.app.handlers.frame_change_post.remove(tourne), dit("feuilleter montre les voisins, l'un après l'autre, puis revient", suite, lambda: M["feuilles"]),
     *([bouton("mirror"), *PAUSE, dit("vue en miroir", lambda: A("VIEW_3D").spaces.active.region_3d.use_view_flip_x)] if bpy.app.version >= (5, 3) else [dit("pas de bouton miroir avant 5.3", lambda: all(z[4][:2] != ("tile", "mirror") for z in fb._zones[vr().as_pointer()]))]), mets(done=True, sym=True, smode="H"), loin, rien, trace(onde), *PAUSE, shot("vue_miroir"),
     lambda: bpy.context.window_manager.print_undo_steps() if hasattr(bpy.context.window_manager, "print_undo_steps") else None]
if __name__ == "__main__": deroule(Q)
