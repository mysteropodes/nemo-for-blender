"""L'image gardée appartient à la compo : zoomer, tirer, tourner, changer de résolution, de couche ou d'exposition n'en jette aucune, et ce qu'elle montre est ce que montre la vue. PARTIE=simple|reglages|lourd"""
import os, sys, time, math; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
P = os.environ.get("PARTIE") or "simple"; N, F0 = 6, 24; CLE = {}
R3 = lambda: A("VIEW_3D").spaces.active.region_3d
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; PROJETS["lourd"](30, 8) if P == "lourd" else simple(30); s = S(); s.use_preview_range, s.frame_preview_start, s.frame_preview_end = True, F0, F0 + N - 1; s.frame_set(F0); recadre()
def nue(): sp = A("VIEW_3D").spaces.active; sp.overlay.show_overlays = sp.show_gizmo = False
def plein():
    calme(); ok("rempli", remplis(4) == N and len(AG.pretes(S())) == N, len(AG.pretes(S()))); CLE.update(AG.plan(S())[1]); CLE["taille"] = {(x[0].width, x[0].height) for x in AG.RESERVE.images.values()}; print("INFO tailles", CLE["taille"], flush=True)
def droite():
    r3 = R3(); r3.view_camera_zoom, r3.view_camera_offset = CLE["z"], CLE["o"]
    if canvas.READY: r3.view_camera_roll, r3.use_view_flip_x = 0, False
    s = S()
    for x, k, v in ((s, "ak_channel", "RGB"), (s, "ak_exposure", 0), (s.render, "preview_pixel_size", "AUTO")):
        if getattr(x, k) != v: setattr(x, k, v)
    if s.ak_alpha: damier()
def note(): CLE["z"], CLE["o"] = R3().view_camera_zoom, tuple(R3().view_camera_offset)
def zoom_(d): return lambda: setattr(R3(), "view_camera_zoom", CLE["z"] + d)
def tire(): R3().view_camera_offset = (.12, -.08)
def damier():
    with vue(): bpy.ops.nemo_kit.viewer(do="alpha")
def bord():
    """Une ligne noire autour du cadre dans l'image gardée se verrait ici : le compositeur a cherché sa place dans la mauvaise zone"""
    a = pixels(AG.RESERVE.prend(CLE[F0])); d = [float(abs(a[i] - a[j]).mean()) for i, j in ((0, 3), (-1, -4))] + [float(abs(a[:, i] - a[:, j]).mean()) for i, j in ((0, 3), (-1, -4))]; ok("l'image va jusqu'à ses bords", max(d) < 6, [round(q, 1) for q in d])
def cas(q, f, meme=True, tol=.6):
    """Le geste ; aucune image ne part ; ce que l'image gardée montre est ce que montre la vue"""
    n = q.replace(" ", "_").replace("'", "").replace("%", "")
    def juge():
        p = AG.plan(S()); b = len(AG.pretes(S())) if p else -1; ok("rien ne part, " + q if meme else "tout change, " + q, b == (N if meme else 0), b); A("VIEW_3D").tag_redraw(); dessine(20 if not logiciel() or AP.reglee(S()) is None else 3); peinte("v_" + n, 6) if AP.reglee(S()) is None else photo("v_" + n)      # une couche seule se recalcule en entier à chaque dessin
    def compare():
        p = AG.plan(S()); t = p and AG.RESERVE.prend(p[1][F0])
        if not t: return ok("à comparer, " + q, not meme)
        C["montre"] = t, 0; G("VIEW_3D", "WINDOW").tag_redraw(); dessine(2); photo("g_" + n); C["montre"] = None
        x, y = lu("v_" + n), lu("g_" + n); r = G("VIEW_3D", "WINDOW"); x, y = (i[r.y + 60:r.y + r.height - 60, r.x + 60:r.x + r.width - 60] for i in (x, y)); d = abs(flou(x - y, 9)).max(2) * 255
        ok("la même image, " + q, (d > 30).mean() * 100 < tol, ("% de points à plus de 30 :", round(float((d > 30).mean() * 100), 3), "max", round(float(d.max()))))
    return [f, rien, rien, rien, juge, compare, droite, rien]
def affine():
    p = AG.plan(S()); ok("agrandie : elle se lit tout de suite, et se refera plus fine au repos", AG.suivante(S(), p, False, F0) is None and AG.suivante(S(), p, True, F0) is not None, (AG.suivante(S(), p, False, F0), AG.suivante(S(), p, True, F0)))
def mieux():
    p = AG.plan(S()); g = apercu_taille(); f, n = AG.suivante(S(), p, True, F0)
    with AI.ailleurs(S(), p[0]): AG.fait(S(), p[0], f, p[1][f], n)
    t = AG.RESERVE.prend(p[1][f]); ok("refaite à la taille voulue, jamais plus que la compo", (t.width, t.height) == g and t.width <= S().render.resolution_x, ((t.width, t.height), g))
def apercu_taille(): from bl_ext.user_default.nemo_kit import apercu_cadre as K; return K.mesure(S(), AI.place(S()))[2]
def demie():
    p = AG.plan(S()); ok("demi-résolution : quatre fois plus d'images dans la même mémoire", abs(AG.octets(S(), p[0]) * 4 / CLE["poids"] - 1) < .02, (AG.octets(S(), p[0]), CLE["poids"])); C["cap"] = AG.capacite(S(), p[0])
def petite():
    p = AG.plan(S())
    with AI.ailleurs(S(), p[0]): r = AI.prend(S(), p[0], F0, 4)
    ok("et se calcule à cette taille", (r[0].width, r[0].height) == apercu_taille(), (r[0].width, r[0].height)); a = pixels(r[0]); b = pixels(AG.RESERVE.prend(CLE[F0])); d = abs(reduite(a) - reduite(b)).max(2); ok("la même compo, en plus petit", (d > 30).mean() < .01, (round(float((d > 30).mean() * 100), 2), round(float(d.max())))); garde_image("demi", a)
def sur_damier():
    """La compo sans son fond, montrée sur le damier : la lecture doit y retrouver les carreaux et les calques"""
    S().objects["Fond"].hide_viewport = True; damier()
def garde_damier(): calme(); remplis(4)
def fond(): S().objects["Fond"].hide_viewport = False
def joue(): AL.joue(bpy.context)
def lit(): C["f"] = C.get("f", set()) | {AL.image()}
def zoome_en_lisant(): R3().view_camera_zoom += 4; R3().view_camera_offset = (.05 * (len(C["f"]) % 3), 0); lit()
def tourne_en_lisant(): canvas.READY and setattr(R3(), "view_camera_roll", R3().view_camera_roll + .1); lit()
def dessous(): ok("sous la lecture, les effets de la vue se reposent", vue_comp() == "DISABLED", vue_comp())
def rendu(): ok("et reviennent à l'arrêt", vue_comp() == C["comp"], (vue_comp(), C["comp"]))
vue_comp = lambda: A("VIEW_3D").spaces.active.shading.use_compositor
def lisait(): ok("la lecture continue pendant qu'on zoome, tire et tourne, sans rien refaire", AL.en_lecture() and AL._lit["calculees"] == 0 and len(C["f"]) > 2, (AL.en_lecture(), AL._lit.get("calculees"), C["f"]))
def poids(): CLE["poids"] = AG.octets(S(), AG.plan(S())[0])
def tourne(a, m=False):
    def f(): r = R3(); r.view_camera_roll = a; r.use_view_flip_x = m
    return f
D = [monte, *[rien] * 6, nue, *[rien] * 4, plein, note, poids, bord]
# tournée, la vue masque les calques d'effets, ici un vignettage à peine visible ; l'image gardée, elle, le garde : d'où un écart admis un peu plus large
VUE = [*cas("sans bouger", lambda: None), *cas("vue réduite", zoom_(-14)), *cas("vue agrandie", zoom_(12)), *cas("au-delà de la compo", zoom_(55)), *cas("vue tirée", tire),
     zoom_(12), rien, affine, mieux, droite, rien,
     *(cas("vue tournée", tourne(.5), tol=2) + cas("vue en miroir", tourne(-.3, True), tol=2) if canvas.READY else [])]
BARRE = [*cas("couche rouge", lambda: setattr(S(), "ak_channel", "R"), tol=1), *cas("exposition", lambda: setattr(S(), "ak_exposure", 1), tol=1), *cas("damier", damier, False), sur_damier, rien, rien, garde_damier, *cas("sur le damier", lambda: None), fond, rien,
     lambda: setattr(S().render, "preview_pixel_size", "2"), rien, rien, demie, petite, *cas("demi-résolution", lambda: setattr(S().render, "preview_pixel_size", "2"), tol=3),
     lambda: C.update(comp=vue_comp()), joue, *[lit] * 4, dessous, *[zoome_en_lisant] * 5, *[tourne_en_lisant] * 4, shot("en_lisant"), lisait, AL.arrete, rien, rien, rendu, droite]
lance(D + (VUE if P != "reglages" else BARRE), .15)
