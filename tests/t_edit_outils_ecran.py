"""Un montage ouvert en grand, à la souris et au clavier : chaque outil, plusieurs plans ensemble, les trous, le volume et les fondus, les verrous, l'entrée et la sortie, les marqueurs, copier et coller, la navette"""
import math, os, struct, subprocess, sys, wave
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from ecran import *
from bl_ext.user_default.nemo_kit import apercu_lecture, edit_clips as ec, edit_commandes, edit_fondu as ef, edit_mode as M, edit_outils as O, edit_place as pl, edit_raccourcis as R, edit_range as er, edit_rogne as rg, edit_son, machine, son_fondu
C, V, N = bpy.context, {}, []


def film():
    """Une vidéo de 200 images dont la couleur change"""
    p, s = os.path.join(OUT, "degrade.mp4"), bpy.data.scenes.new("film")
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.fps, s.frame_start, s.frame_end = 160, 90, 100, 25, 1, 200
    s.sequence_editor_create()
    for i in range(8):
        s.sequence_editor.strips.new_effect(str(i), "COLOR", 1, 1 + 25 * i, length=25).color = i / 8, .4, 1 - i / 8
    s.render.image_settings.media_type = "VIDEO"
    s.render.ffmpeg.format, s.render.ffmpeg.codec, s.render.filepath, s.render.use_file_extension = "MPEG4", "H264", p, False
    bpy.ops.render.render(animation=True, scene=s.name); bpy.data.scenes.remove(s)
    return bpy.data.images.load(p)
def debut():
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    s = S(); s.name = "Un"; s[ec.MONTAGE] = 1; V["film"] = film()
    q = os.path.join(OUT, "ton.wav")
    with wave.open(q, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i * .3) * (i % 4000) / 4000)) for i in range(32000)))
    V["son"] = bpy.data.sounds.load(q)
    bpy.ops.nemo_kit.edit()
def refait():
    """Trois plans de 50 images qui se suivent et un son dessous"""
    s = S(); s.timeline_markers.clear(); s.use_preview_range = False; s.pop(ec.VERROUS, None); M.sel.clear(); M.E["trou"] = None; O.change("V")
    with ef.geste(C, s): ec.ote(C, s, list(ec.lis(s).clips))
    N.clear()
    with ef.geste(C, s):
        for i in range(3):
            k = ec.pose(C, V["film"], s.frame_start, 1); rg.T().move_span(k, 50 * i - 60, True); ec.sale(s)
            ec.borne(s, ec.lis(s).clip(k.name), s.frame_start + 50 * i, s.frame_start + 50 * i + 49); N.append(k.name)
        N.append(ec.pose(C, V["son"], s.frame_start + 25, 1).name)
    s.frame_end = s.frame_start + 249; s.frame_set(s.frame_start + 20); M.ajuste(M.vue.ouvert); M.vue.pps = 90; ec.sale(); er.oublie(); bpy.ops.ed.undo_push(message="Trois plans"); M.redessine()


def m(): return ec.lis(S())
def L(): return M.place(er.mesure(), M.vue.ouvert)
def vu(son=False): return sorted((c.a - m().debut, c.b - m().debut) for c in m().clips if c.son == son)
def de(n): c = m().clip(n); return c.a - m().debut, c.b - m().debut
def dedans(n): c = m().clip(n); return c.a - round(rg.glisse_dedans(c)["ak_start"])
def pt(x, y):
    r = G("NODE_EDITOR", "WINDOW"); u = M.u(); return r.x + x * u, r.y + r.height - y * u
def en(f, rang, part=.6):
    """Le point de cette image (depuis le début), dans cette rangée"""
    l = L(); return pt(l.X(f / m().ips), l.y + l.Y[rang] + l.A[rang] * part)
def bouge(a, b, **k):
    """Presse en a(), va en b(), lâche"""
    def f(q):
        def g():
            (x0, y0), (x1, y1) = V.setdefault("de", a()), V.setdefault("vers", b())
            if q == 0: ev(x0 - 3, y0, **k); ev(x0, y0, **k)
            elif q == 1: ev(x0, y0, "LEFTMOUSE", "PRESS", **k)
            elif q < 6: ev(x0 + (x1 - x0) * (q - 1) / 4, y0 + (y1 - y0) * (q - 1) / 4, **k)
            else: ev(x1, y1, "LEFTMOUSE", "RELEASE", **k); V.pop("de"); V.pop("vers")
        return g
    return [lambda: (V.pop("de", 0), V.pop("vers", 0)), *(f(q) for q in range(7)), rien]
def cle(k, **q): return lambda: touche(k, "NODE_EDITOR", **q)
def lache_cmd(): touche({"oskey": "OSKEY", "ctrl": "LEFT_CTRL"}[machine.CMD], "NODE_EDITOR")
def tete(f): return lambda: S().frame_set(S().frame_start + f)
def voit(nom, bon, *plus):
    def f():
        try: r = bon()
        except Exception as e: r = False; print("ERREUR", nom, repr(e))
        ok(nom, r, (vu(), vu(True), len(M.sel), *[p() for p in plus]))
    return f
def outil(k, a, b, nom, bon, *plus, **q): return [refait, cle(k), *bouge(a, b, **q), voit(nom, bon, *plus)]
def pres(v, w, d=1): return abs(v - w) <= d
V1, SON = 1, 2
calme = quand(lambda: M.vue.vise is None, 2)


souris = [
    *outil("B", lambda: en(46, V1), lambda: en(36, V1), "B : la fin rognée, la suite vient", lambda: vu() == [(0, 39), (40, 89), (90, 139)] or pres(vu()[0][1], 39) and vu()[1][0] == vu()[0][1] + 1 and vu()[2][0] == vu()[1][1] + 1 and vu(True)[0][0] < 26),
    *outil("N", lambda: en(52, V1), lambda: en(62, V1), "N : la coupe se déplace, rien d'autre", lambda: 57 < de(N[1])[0] < 63 and de(N[0])[1] == de(N[1])[0] - 1 and de(N[2]) == (100, 149)),
    *outil("Y", lambda: en(75, V1), lambda: en(95, V1), "Y : le contenu glisse, le plan reste", lambda: vu() == [(0, 49), (50, 99), (100, 149)] and pres(dedans(N[1]), 40, 2), lambda: dedans(N[1])),
    *outil("U", lambda: en(75, V1), lambda: en(65, V1), "U : le plan coulisse, ses voisins s'ajustent", lambda: pres(de(N[1])[0], 40) and de(N[1])[1] - de(N[1])[0] == 49 and de(N[2])[1] == 149 and de(N[2])[0] == de(N[1])[1] + 1),
    *outil("R", lambda: en(147, V1), lambda: en(197, V1), "R : le dernier plan ralentit", lambda: pres(de(N[2])[1], 199, 2) and pres(rg.allure(m().clip(N[2])), 50, 2), lambda: rg.allure(m().clip(N[2]))),
    *outil("A", lambda: en(75, V1), lambda: en(95, V1), "A : tout ce qui suit part ensemble", lambda: de(N[0]) == (0, 49) and pres(de(N[1])[0], 70) and de(N[2])[0] == de(N[1])[1] + 1 and vu(True)[0][0] == 25),
    *outil("T", lambda: en(50.6, V1), lambda: en(60, V1), "T sur une coupe : la déplace", lambda: de(N[2]) == (100, 149) and pres(de(N[1])[0], 60, 2)),
    *outil("T", lambda: en(75, V1, .3), lambda: en(95, V1, .3), "T en haut d'un plan : son contenu", lambda: vu() == [(0, 49), (50, 99), (100, 149)] and pres(dedans(N[1]), 40, 2), lambda: dedans(N[1])),
    *outil("T", lambda: en(75, V1, .8), lambda: en(65, V1, .8), "T en bas : le fait coulisser", lambda: pres(de(N[1])[0], 40) and de(N[1])[1] - de(N[1])[0] == 49),
    *outil("V", lambda: en(148.6, V1), lambda: en(130, V1), "V et Cmd sur un bord : la suite suivrait", lambda: pres(de(N[2])[1], 131, 2), oskey=True), lache_cmd,
    refait, *bouge(lambda: en(75, V1), lambda: en(175, V1), alt=True), lambda: touche("LEFT_ALT", "NODE_EDITOR"), voit("Alt : une copie part, l'original reste", lambda: len(vu()) == 4 and vu()[1] == (50, 99) and pres(vu()[3][0], 150)),
    refait, *bouge(lambda: en(55, 0), lambda: en(120, V1)), voit("un cadre prend les plans qu'il touche", lambda: {q[2] for q in M.sel} == {N[1], N[2]}),
    *bouge(lambda: en(75, V1), lambda: en(125, V1)), voit("et ils se tirent ensemble", lambda: pres(vu()[1][0], 100) and vu()[2][0] == vu()[1][1] + 1),
    lambda: clic(*en(75, V1)), rien, voit("un clic dans le vide choisit le trou", lambda: M.E["trou"] is not None, lambda: M.E["trou"]), shot("outils_trou"), cle("DEL"), rien, voit("Suppr le referme", lambda: vu() == [(0, 49), (50, 99), (100, 149)]),
    refait, lambda: clic(*pt(pl.GOUTTIERE - 51, L().y + L().Y[V1] + L().A[V1] / 2)), rien, voit("le cadenas verrouille la piste", lambda: ec.verrous(S()) == {"V1"}, lambda: ec.verrous(S())), *bouge(lambda: en(75, V1), lambda: en(175, V1)), voit("un plan verrouillé ne bouge pas", lambda: vu() == [(0, 49), (50, 99), (100, 149)]),
    refait, *bouge(lambda: pt(L().X(2), edit_son.y_volume(L().boite(m().clip(N[3])), 0)), lambda: pt(L().X(2), edit_son.y_volume(L().boite(m().clip(N[3])), -12))), voit("la ligne du son baisse le volume", lambda: pres(m().clip(N[3]).k.ak_niveau, -12, 2) and vu(True)[0][0] == 25, lambda: m().clip(N[3]).k.ak_niveau),
    *bouge(lambda: pt(edit_son.ronds(L().boite(m().clip(N[3])), m().clip(N[3]), L(), m())[0], edit_son._corps(L().boite(m().clip(N[3])))[0]), lambda: en(50, SON)), voit("le rond fait un fondu", lambda: pres(m().clip(N[3]).k.get(son_fondu.DEBUT, 0), 25, 2), lambda: m().clip(N[3]).k.get(son_fondu.DEBUT)), shot("outils_son")]
echap = [
    refait, *[lambda: ev(*en(46, V1)), cle("B"), lambda: ev(*en(46, V1)), lambda: ev(*en(46, V1), "LEFTMOUSE", "PRESS"), lambda: ev(*en(40, V1)), lambda: ev(*en(20, V1)), rien, shot("outils_rogne"), lambda: V.update(pendant=vu()), lambda: ev(*en(20, V1), "ESC", "PRESS"), rien, lambda: ev(*en(20, V1), "LEFTMOUSE", "RELEASE"), rien],
    voit("Échap pendant le geste remet tout", lambda: V["pendant"] != vu() and vu() == [(0, 49), (50, 99), (100, 149)], lambda: V["pendant"])]
clavier = [
    refait, tete(70), cle("Q"), rien, voit("Q rogne le début et referme", lambda: vu() == [(0, 49), (50, 79), (80, 129)] and S().frame_current == S().frame_start + 50, lambda: S().frame_current), lambda: bpy.ops.ed.undo(), rien, voit("et s'annule d'un coup", lambda: vu() == [(0, 49), (50, 99), (100, 149)]),
    refait, tete(70), cle("W"), rien, voit("W rogne la fin et referme", lambda: vu() == [(0, 49), (50, 69), (70, 119)]),
    refait, tete(20), cle("DOWN_ARROW"), rien, cle("DOWN_ARROW"), rien, voit("flèche du bas : de coupe en coupe", lambda: S().frame_current == S().frame_start + 50, lambda: S().frame_current), cle("UP_ARROW"), rien, voit("flèche du haut : retour", lambda: S().frame_current == S().frame_start + 25, lambda: S().frame_current),
    refait, tete(60), cle("I"), rien, tete(79), cle("O"), rien, voit("I et O posent l'entrée et la sortie", lambda: S().use_preview_range and (S().frame_preview_start - S().frame_start, S().frame_preview_end - S().frame_start) == (60, 79)), shot("outils_io"), cle("E", shift=True), lambda: touche("LEFT_SHIFT", "NODE_EDITOR"), rien,
    voit("Maj+E extrait et referme", lambda: vu() == [(0, 49), (50, 59), (60, 79), (80, 129)] and not S().use_preview_range),
    refait, tete(33), cle("M"), rien, tete(90), cle("M"), rien, voit("M pose des marqueurs", lambda: sorted(k.frame - S().frame_start for k in S().timeline_markers) == [33, 90]),
    refait, tete(75), cle("D"), rien, voit("D choisit le plan sous la tête", lambda: [q[2] for q in M.sel] == [N[1]]), lambda: commande(*en(75, V1), "C"), rien, tete(200), lambda: commande(*en(75, V1), "V"), rien, voit("copier, coller à la tête de lecture", lambda: vu() == [(0, 49), (50, 99), (100, 149), (200, 249)] and len(M.sel) == 1),
    refait, tete(75), cle("D"), rien, cle("RIGHT_ARROW", alt=True), lambda: touche("LEFT_ALT", "NODE_EDITOR"), rien, voit("Alt et flèche : une image plus loin", lambda: de(N[1]) == (51, 100)),
    refait, tete(75), cle("F", shift=True), lambda: touche("LEFT_SHIFT", "NODE_EDITOR"), rien, voit("Maj+F fige la suite du plan", lambda: vu() == [(0, 49), (50, 74), (75, 99), (100, 149)] and "ak_remap" in rg.remap.film(m().clip(M.sel[0][2]).k)),
    refait, lambda: commande(*en(75, V1), "A"), rien, voit("Cmd+A prend tout", lambda: len(M.sel) == 4),
    refait, tete(100), cle("J"), rien, rien, rien, cle("K"), rien, voit("J recule, K arrête", lambda: S().frame_current < S().frame_start + 98 and not R._nav["v"], lambda: S().frame_current),
    refait, tete(10), cle("L"), rien, rien, voit("L lit", lambda: apercu_lecture.en_lecture() or W().screen.is_animation_playing), cle("L"), rien, rien, voit("encore L : deux fois plus vite", lambda: R._nav["v"] == 2, lambda: dict(R._nav)), cle("K"), rien,
    cle("ESC"), cle("ESC"), calme, voit("Échap : retour au bac à sable, avec l'outil de sélection", lambda: M.vue.ouvert is None and M.E["outil"] == "V"), cle("B"), rien, voit("les touches du montage n'y font rien", lambda: M.E["outil"] == "V")]
def ici(): z = M.zone(); return bpy.context.temp_override(window=z[0], area=z[1], region=z[2])
def fait(do):
    def f():
        with ici(): bpy.ops.nemo_kit.edit_fait(do=do)
    return f
def vitesse(suite):
    def f():
        with ici(): bpy.ops.nemo_kit.edit_vitesse(v=50, suite=suite)
    return f
def ouvre(op, **k):
    def f():
        with ici(): getattr(bpy.ops.wm, op)(**k)
    return f
def image():
    p = os.path.join(OUT, "autre.png"); i = bpy.data.images.new("autre", 160, 90); i.generated_color = 1, .8, 0, 1; i.filepath_raw, i.file_format = p, "PNG"; i.save(); bpy.data.images.remove(i); return bpy.data.images.load(p)
prend = lambda *q: lambda: O.choisit(C, M.vue.ouvert, [m().clip(N[i]) for i in q])
menus = [
    refait, prend(1), ouvre("call_menu", name="AK_MT_edit_plan"), rien, rien, shot("outils_menu"), esc, rien, ouvre("call_panel", name="AK_PT_edit_touches"), rien, rien, shot("outils_touches"), esc, rien,
    refait, prend(1), vitesse(True), rien, voit("la vitesse à 50 % pousse la suite", lambda: vu() == [(0, 49), (50, 149), (150, 199)] and rg.allure(m().clip(N[1])) == 50),
    refait, prend(1), vitesse(False), rien, voit("ou s'arrête au plan suivant", lambda: vu() == [(0, 49), (50, 99), (100, 149)] and pres(rg.allure(m().clip(N[1])), 50)),
    refait, tete(75), prend(1), fait("COUPER"), rien, voit("couper", lambda: len(vu()) == 4), prend(1), fait("RECOLLE"), rien, voit("puis recoller", lambda: vu() == [(0, 49), (50, 99), (100, 149)]),
    refait, prend(1), fait("REFERMER"), rien, voit("supprimer et refermer : tout ce qui suit vient, sur toutes les pistes", lambda: vu() == [(0, 49), (50, 99)] and vu(True) == [(25, 124)]),
    refait, prend(0), fait("RETIRER"), rien, prend(1), fait("REFERME"), rien, voit("refermer tous les trous de la piste", lambda: vu() == [(0, 49), (50, 99)]),
    refait, lambda: R.remplace(M.vue.ouvert, N[1], image()), rien, voit("remplacer : même place, autre média", lambda: vu() == [(0, 49), (50, 99), (100, 149)] and m().clip(M.sel[0][2]).genre == "IMAGE" and de(M.sel[0][2]) == (50, 99)), shot("outils_remplace"),
    refait, lambda: fait("COUPE")(), prend(1), fait("COUPE"), rien, voit("couper et garder", lambda: vu() == [(0, 49), (100, 149)]), lambda: bpy.ops.ed.undo(), rien, voit("annuler le rend", lambda: vu() == [(0, 49), (50, 99), (100, 149)])]
QUOI = os.environ.get("AK_PART")                          # « souris », « echap », « menus » ou « clavier » : une partie de l'essai
lance([debut, rien, rien, quand(lambda: M.E["vu"], 2), lambda: M.entre(C, er.lis()["edits"][0]["id"]), calme, rien, *{"clavier": clavier, "souris": souris, "echap": echap, "menus": menus}.get(QUOI, souris + echap + menus + clavier)])
