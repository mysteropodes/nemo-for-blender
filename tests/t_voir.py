"""Plusieurs viewers : l'un tenu par son cadenas montre sa compo pendant qu'on travaille dans une autre, à jour, au même endroit que la vue. PARTIE=simple|fusion|deux|projet"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import voir, voir_vue as VV, voir_image as VI, comp_layer as CL, comp_ui, docking, zones, floating
P = os.environ.get("PARTIE") or "simple"; D = {}
def op(do, nom="", valeur=""):
    with vue(): return bpy.ops.nemo_kit.voir(do=do, nom=nom, valeur=valeur)
def pret(k="V1"): return lambda: k in voir.etat and voir.etat[k].tex is not None and voir.etat[k].fin and not voir.etat[k].vieux and not docking.etapes.occupe()
att = lambda k="V1": quand(pret(k), 2, 200)
def image(k="V1"): return pixels(voir.etat[k].tex)
def pareil(q, a, b, tol=.6):
    d = abs(reduite(a, 80, 45) - reduite(b, 80, 45)).max(2); part = float((d > 24).mean() * 100); ok(q, part < tol, ("% :", round(part, 2), "max", round(float(d.max()))))
def neuve(s, n=16):
    """La compo s prise dans la vue elle-même, par l'aperçu en mémoire : la référence"""
    f = s.frame_current; at = AI.place(s)
    with AI.ailleurs(s, at): return pixels(AI.prend(s, at, f, ech(4))[0])
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; simple(60); D["A"] = S(); D["A"].name = "Logo"
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
def film():
    D["B"] = S(); S().name = "Film"; compo(1280, 720, n=60, color=(.3, .05, .05)); ajoute("ELLIPSE", "Gros", color=(.2, .8, .9), s=.8, x=-4)
    with vue(): k = CL.place(bpy.context, D["A"])
    k.scale = (.5, .5, 1); o = ajoute("RECT", "Voile", color=(.9, .8, .1), s=.4, x=3)
    if P == "fusion": o.active_material.ak_mode = "MULTIPLY"; effet(ajoute("ADJUST", "Réglage"), "vignette")
    S().frame_set(30)
def ref(): D["film"] = neuve(D["B"])
def ouvre(): ok("un viewer de plus", op("NEW") == {"FINISHED"})
def range_():
    Z = zones.zones(W().screen); ok("à droite de la compo, qui garde sa place", "V1" in Z and "VIEW" in Z and Z["V1"].x > Z["VIEW"].x and abs(Z["V1"].width / Z["VIEW"].width - 1) < .1, {k: (a.x, a.width) for k, a in Z.items()})
    ok("cadenas fermé sur la compo ouverte", voir.compo("V1") == D["B"] and voir.etat["V1"].tient); pareil("il montre la compo", image(), D["film"]); photo("ouvert")
def logo():
    with vue(): comp_ui.go(bpy.context, D["A"])
def reste():
    ok("on travaille dans l'autre compo", S() == D["A"]); ok("le viewer est resté sur la sienne", voir.compo("V1") == D["B"]); ok("les deux têtes de lecture vont ensemble", VI.image_de(D["B"], S()) == S().frame_current, (D["B"].frame_current, S().frame_current)); D["f"] = image(); photo("deux")
def retouche(): S().objects["Carré"].scale = (.9, .9, 1); S().objects["Carré"].location.x = 0; D["n"] = VV._vie["compte"]
def suivi():
    o = S().objects["Carré"]; ok("les poignées du calque retouché suivent", abs(o.matrix_world.to_scale().x - .9) < 1e-4, tuple(o.matrix_world.to_scale()))
    d = abs(image() - D["f"]).max(2) if image().shape == D["f"].shape else None; ok("ce qu'on change dans l'une se voit dans l'autre", d is not None and 1 < (d > 40).mean() * 100 < 60, d is not None and round(float((d > 40).mean() * 100), 1)); photo("retouche"); D["calme"] = VV._vie["compte"]
def repos(): ok("au repos, plus rien ne se calcule", VV._vie["compte"] == D["calme"], VV._vie["compte"] - D["calme"])
def calme_(): D["calme"] = VV._vie["compte"]
def reserve():
    s = S(); s.use_preview_range, s.frame_preview_start, s.frame_preview_end = True, 0, 3; calme(); remplis(4); D["pretes"] = len(AG.pretes(s)); voir.etat["V1"].vieux = True
def gardees(): n = len(AG.pretes(S())); ok("un viewer qui se met à jour ne jette pas l'aperçu gardé", n == D["pretes"] == 4, (n, D["pretes"]))
def avance(): S().frame_set(10)
def suit(): ok("la tête de lecture entraîne le viewer", D["B"].frame_current == VI.image_de(D["B"], S()) == 10, D["B"].frame_current); D["f10"] = image()
def joue(): D["n"] = VV._vie["compte"]; AL.joue(bpy.context)
def lit():
    ok("la compo se lit", W().screen.is_animation_playing or AG._vie["lit"]); ok("pendant la lecture, les viewers attendent", VV._vie["compte"] - D["n"] <= 1, VV._vie["compte"] - D["n"])
def arrete(): AL.joue(bpy.context)
def reprend_(): S().frame_set(10)
def ouvre_lui(): op("OPEN", "V1")
def compare():
    ok("double-clic : sa compo s'ouvre", S() == D["B"] and S().frame_current == 10, (S().name, S().frame_current)); pareil("et la vue montre la même chose que lui", neuve(D["B"]), D["f10"])
def libre(): op("LOCK", "V1"); op("NEW")
def deux():
    ok("deux viewers en plus", {"V1", "V2"} <= set(zones.zones(W().screen))); op("HOLD", "V2", "Logo"); ok("cadenas ouvert : il suit", voir.compo("V1") == S())
def trois(): ok("chacun sa compo", voir.compo("V2") == D["A"] and voir.compo("V1") == D["B"]); photo("trois"); op("ZOOM", "V2", "200")
def zoome():
    v = voir.etat["V2"]; ok("200 % : calculé à la taille de la compo, pas plus", (v.tex.width, v.tex.height) == (1920, 1080), (v.tex.width, v.tex.height)); photo("zoom"); op("ZOOM", "V2", "")
def souris():
    k, _w, a, r = next(z for z in voir.zones() if z[0] == "V2"); D["z"] = voir.echelle(voir.etat["V2"], D["A"], r); x, y = r.x + r.width // 2, r.y + r.height // 2; ev(x, y); ev(x, y, "WHEELUPMOUSE", "PRESS")
def molette(): k, _w, a, r = next(z for z in voir.zones() if z[0] == "V2"); ok("la molette zoome", abs(voir.echelle(voir.etat["V2"], D["A"], r) / D["z"] - 1.2) < .01, voir.etat["V2"].zoom); x, y = r.x + r.width // 2, r.y + r.height // 2; D["c"] = voir.etat["V2"].centre; D["xy"] = x, y
def appuie(): ev(*D["xy"], "LEFTMOUSE", "PRESS")
def bouge_(): ev(D["xy"][0] + 30, D["xy"][1] + 20)
def encore(): ev(D["xy"][0] + 40, D["xy"][1] + 20)
def lache(): ev(D["xy"][0] + 40, D["xy"][1] + 20, "LEFTMOUSE", "RELEASE")
def tiree(): c = voir.etat["V2"].centre; ok("tirer déplace l'image", abs(c[0] - D["c"][0] - 40) < 2 and abs(c[1] - D["c"][1] - 20) < 2, (D["c"], c)); ok("sans toucher aux calques", S() == D["B"])
def detache():
    with vue(): bpy.ops.nemo_kit.pane(pane="V2", do="FLOAT")
def dehors(): ok("détaché dans sa fenêtre", floating.state("V2") == "FLOAT", floating.state("V2")); ok("il montre toujours sa compo", voir.compo("V2") == D["A"] and voir.etat["V2"].tex is not None)
def rentre():
    with vue(): bpy.ops.nemo_kit.pane(pane="V2", do="DOCK")
def annule():
    with vue(): bpy.ops.ed.undo_push(message="essai"); bpy.data.objects["Carré"].location.y = 2; bpy.ops.ed.undo_push(message="essai 2"); bpy.ops.ed.undo()
def apres(): ok("annuler garde les viewers et leurs cadenas", {"V1", "V2"} <= set(zones.zones(W().screen)) and voir.compo("V2") is not None and voir.compo("V2").name == "Logo", (list(zones.zones(W().screen)), voir.compo("V2")))
def garde(): D["B"].name if False else None; bpy.data.scenes["Logo"].name = "Marque"; D["blend"] = OUT + "/viewers.blend"; bpy.ops.wm.save_as_mainfile(filepath=D["blend"]); bpy.ops.wm.open_mainfile(filepath=D["blend"])
def relu(): ok("projet relu : chaque cadenas retrouve sa compo, même renommée", voir.compo("V2") is not None and voir.compo("V2").name == "Marque" and voir.etat["V2"].tex is not None, (voir.compo("V2"), list(voir.etat))); photo("relu")
def ferme(): op("CLOSE", "V2"); op("CLOSE", "V1")
def fini(): Z = zones.zones(W().screen); ok("fermés, la compo reprend sa place", not any(voir.est(k) for k in Z) and not voir.etat, list(Z)); ok("rien ne reste dans le projet", voir.CLE not in W().screen); photo("fini")
if os.environ.get("DIAGV"):
    def dit(s, dg):
        if not VV._vie["occupe"]: print("DIAG", s.name, [(u.id.name, u.is_updated_geometry, u.is_updated_transform, u.is_updated_shading) for u in dg.updates][:6], VV._vie["compte"], round(time.time() % 1000, 1), flush=True)
    bpy.app.handlers.depsgraph_update_post.append(dit)
r3 = [rien] * 3; r8 = [rien] * 8
L = [monte, *r8, film, *r8, ref, ouvre, *r3, att(), range_, logo, *r3, att(), reste, retouche, *r3, att(), suivi]
if P in ("simple", "fusion"): L += [*r8, repos, reserve, *r3, att(), gardees, avance, *r3, att(), suit, joue, *r8, lit, arrete, rien, reprend_, *r3, att(), ouvre_lui, *r3, compare]
if P == "deux": L += [ouvre_lui, *r3, libre, *r8, deux, *r3, att("V2"), calme_, *r8, repos, trois, *r3, att("V2"), zoome, souris, *r3, molette, appuie, bouge_, encore, lache, rien, tiree]
if P == "projet": L += [libre, *r8, deux, *r3, att("V2"), detache, *r8, att("V2"), dehors, rentre, *r8, annule, *r8, apres, garde, *r8, *r8, att("V2"), relu, ferme, *r8, fini]
lance(L)
