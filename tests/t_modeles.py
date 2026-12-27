"""Sans fenêtre : ce qu'il faut autour des réglages exposés. La police de chaque copie, ce qu'un calque propose, la liste collée, et mes modèles d'un projet à l'autre."""
import os, sys, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, couleurs, expose as ex, expose_calque as ec, expose_copies as cp, expose_habit as eh, expose_ops, expose_variantes as va_, folders, fx, layers, liste_collee as li, modeles, sysfonts, units
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects
def essai(f):
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: traceback.print_exc(); ok(f.__name__, False)
def va(s): C.window.scene = s; commun.sc = s; globals()["sc"] = s
def tri(s=None): s = s or C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def vide(nom="Hote"):
    for s in list(D.scenes)[1:]: D.scenes.remove(s)
    va(D.scenes[0]); compo(); C.scene.name = nom; C.scene.frame_start, C.scene.frame_end = 1, 50; return C.scene
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=.2):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def carte(w=480, h=270):
    s = D.scenes.new("Carte"); comp.setup(s, w, h, 25, 2, (0, 0, 0), "2D", 1); va(s)
    lay("RECT", "Fond", (1, 0, 0), 0, 0, .3); lay("ELLIPSE", "Point", (1, 0, 0), 1.6, .7, .1); t = lay("TEXT", "Titre", (1, 1, 0), 0, 0, .5); t.data.body = "Bonjour"; tri(); return s
def expo(s, *L, nom=""): e, why = ex.add(s, [(o, p, i) for o, p, i in L], nom); return e if not why else print("REFUS", why) or e
def met(k, e, v): eh.give(k, e, v); C.view_layer.update(); tri()
def membres(k): return {comp_lien.title(x): x for x in cl.every(cl.scan(C.scene, k))}
def rgb(o): return tuple(round(v, 3) for v in ex.raw(o, ex.COL)[:3])
def autre():
    """Une deuxième police, quelle que soit la machine : celle que le kit apporte"""
    from bl_ext.user_default.nemo_kit.style import FONT
    return D.fonts.load(FONT, check_existing=True)
def police():
    A = vide(); B = carte(); va(A); k, q = cl.place(C, B), cl.place(C, B); tri(); f, t = autre(), O["Titre"]; f0 = t.data.font
    ep = expo(B, (t, ex.POL, None)); ok("la police s'expose", ep.genre == "POL" and ep.nom == "Titre : Police", (ep.genre, ep.nom)); tri(); ok("chaque copie part de celle de l'original", k["ak_rg1"] == f0 and not eh.changed(k, ep), k.get("ak_rg1"))
    ok("pas de police sur une forme", ex.why_not(O["Fond"], ex.POL) != ""); ok("clic droit sur le champ Police", expose_ops.fields(t, "font", t.data) == ex.POL and expose_ops.fields(t, "body", t.data) == ex.TXT)
    met(k, ep, f); m, n = membres(k), membres(q); ok("une copie change de police", m["Titre"].data.font == f and n["Titre"].data.font == f0 and t.data.font == f0 and eh.changed(k, ep), [z["Titre"].data.font.name for z in (m, n, O)]); ok("stable", not cl.settle(A) and not cl.owed(A))
    ok("les mots ne sont pas exposés : ils suivent", not ex.find(B, t, ex.TXT)); t.data.body = "Salut"; t.data.size *= 1.5; tri(); m, n = membres(k), membres(q); ok("l'original change de mots et de taille", all(z["Titre"].data.body == "Salut" and abs(z["Titre"].data.size - t.data.size) < 1e-6 for z in (m, n)) and m["Titre"].data.font == f, [z["Titre"].data.body for z in (m, n)])
    m["Titre"].data.body = "Ici"; m["Titre"].data.update_tag(); m["Titre"].update_tag(); C.view_layer.update(); tri(); ok("des mots tapés sur la copie remontent, la police non", t.data.body == "Ici" and membres(q)["Titre"].data.body == "Ici" and t.data.font == f0 and membres(k)["Titre"].data.font == f, (t.data.body, t.data.font.name))
    n = membres(q); n["Titre"].data.font = f; n["Titre"].update_tag(); C.view_layer.update(); tri(); ok("police changée sur place : c'est le réglage de cette copie", q["ak_rg1"] == f and t.data.font == f0, q["ak_rg1"]); eh.reset(q, ep); tri()
    et = expo(B, (t, ex.TXT, None)); ep = B.ak_expose[0]; tri(); met(k, et, "Deux"); m = membres(k); ok("texte et police ensemble", m["Titre"].data.body == "Deux" and m["Titre"].data.font == f and t.data.body == "Ici", (m["Titre"].data.body, m["Titre"].data.font.name))
    t.data.align_x = "RIGHT"; tri(); m = membres(k); ok("le reste du style suit encore", m["Titre"].data.align_x == "RIGHT" and m["Titre"].data.font == f and m["Titre"].data.body == "Deux")
    v = va_.keep(k, "Annonce"); va_.wear(q, v); tri(); ok("une variante retient la police", membres(q)["Titre"].data.font == f and va_.active(q, v), membres(q)["Titre"].data.font.name); va_.wear(q, v); tri(); ok("et la rend", membres(q)["Titre"].data.font == f0)
    ok("envoyée à l'original", eh.push(A, k, ep) == ""); tri(); ok("les autres la prennent", t.data.font == f and membres(q)["Titre"].data.font == f)
    eh.reset(k, ep); ex.drop(B, B.ak_expose[1]); ex.drop(B, B.ak_expose[0]); tri(); m = membres(k); ok("plus exposée : le dessin est de nouveau partagé", m["Titre"].data == t.data and "ak_rg1" not in k)
    ep = expo(B, (t, ex.POL, None)); tri(); met(k, ep, f0); p = os.path.join(OUT, "police.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    with D.temp_data() as d:
        with d.libraries.load(p) as (a, b): b.objects = list(a.objects)
        L = sorted({o.data.font.name for o in d.objects if o.type == "FONT"}); ok("le fichier garde les deux polices", len(L) == 2, L)
def propose():
    A = vide(); B = carte(); t = O["Titre"]; G = lambda L: [(g, n, len(q)) for g, n, q in L]
    ok("un texte : ses mots, sa police, sa couleur", G(ec.principaux(B, t)) == [("TXT", "Texte", 1), ("POL", "Police", 1), ("COL", "Couleur", 1)], G(ec.principaux(B, t)))
    L = ec.principaux(B, O["Fond"]); ok("une couleur que deux calques ont : ensemble d'abord, seule ensuite", G(L) == [("COL", "Rouge", 2), ("COL", "Couleur", 1)] and L[0][2][0][0] == O["Fond"], G(L))
    ok("rien de pris", ec.pris(B, L[0][2]) is None and ec.combien(B, O["Fond"]) == 0); e = expo(B, *L[0][2], nom="Rouge"); ok("prise pour les deux", ec.pris(B, L[0][2]) == e and ec.pris(B, L[1][2]) == e and ec.combien(B, O["Point"]) == 1)
    ok("la place", [q[1] for q in ec.place(t)] == ["Position", "Échelle", "Rotation", "Opacité"]); i = fx.add(C, O["Fond"], "blur"); E = ec.effets(O["Fond"]); ok("les réglages d'un effet", len(E) == 1 and any(g == "NUM" for g, _n, _q in E[0][1]), E and [n for _g, n, _q in E[0][1]])
def texte():
    """La liste collée, sans Blender"""
    ok("un tableur", li.lignes("Titre\tPrix\nTable\t49 €\n\nLampe\t35 €\n") == [["Titre", "Prix"], ["Table", "49 €"], ["Lampe", "35 €"]]); ok("une liste simple garde ses virgules", li.lignes("Bonjour, toi\r\nSalut") == [["Bonjour, toi"], ["Salut"]])
    ok("point-virgule, lignes inégales", li.lignes("a;b\nc") == [["a", "b"], ["c", ""]]); ok("la virgule d'un fichier", li.lignes('\ufeffa,"b, c"', True) == [["a", "b, c"]]); ok("un mot sur deux lignes, comme le copie un tableur", li.lignes('"un\ndeux"\t3') == [["un\ndeux", "3"]])
    ok("titres reconnus, dans un autre ordre", li.titres([["prix", " TITRE", "Note"]], ["Titre", "Prix"]) == [1, 0, None]); ok("sans titres", li.titres([["Table", "49"]], ["Titre", "Prix"]) is None)
    ok("nombres", [li.nombre(t) for t in ("1 234,5 %", "-3", "12px", "douze", "", "nan")] == [1234.5, -3, 12, None, None, None], [li.nombre(t) for t in ("1 234,5 %", "-3", "12px", "douze", "", "nan")]); ok("deux nombres", li.nombres("120 x 40", 2) == [120, 40] and li.nombres("120", 2) is None)
    ok("couleurs", li.couleur("#f80") == (1, 0x88 / 255, 0) and li.couleur("FF8800") == li.couleur("#f80") and li.couleur("bleu") is None); ok("cases", (li.case("Oui"), li.case("non"), li.case("?")) == (True, False, None))
def lot():
    """Une liste devient des copies"""
    A = vide(); A.frame_end = 400; B = carte(200, 100); t = O["Titre"]; T.prepare_opacity(O["Fond"])
    et, ec_, eo, ep = expo(B, (t, ex.TXT, None), nom="Titre"), expo(B, (O["Fond"], ex.COL, None), nom="Fond"), expo(B, (O["Fond"], ex.OPA, None), nom="Opacité"), expo(B, (O["Point"], "location", None), nom="Place"); va(A)
    n = lambda e: ex.key(next(q for q in B.ak_expose if q.nom == e))
    k = cl.place(C, B); tri(); L = li.lignes("Table\t#0000ff\t40\t50 x 20\nLampe\t\t150\nChaise\tbleu\t10"); K, bad = cp.remplit(C, B, L, "SUITE", True)
    ok("trois copies, la première reprise", len(K) == 3 and K[0] == k and len(cl.uses(A)) == 3, len(cl.uses(A))); ok("les mots", [q[n("Titre")] for q in K] == ["Table", "Lampe", "Chaise"]); ok("la couleur, telle qu'elle est écrite", couleurs.hexa(K[0][n("Fond")]) == "0000FF" and not eh.changed(K[1], next(e for e in B.ak_expose if e.nom == "Fond")))
    ok("les nombres, dans leurs limites", [K[i][n("Opacité")] for i in range(3)] == [40, 100, 10], [K[i][n("Opacité")] for i in range(3)]); ok("deux axes", [round(v, 3) for v in K[0][n("Place")]] == [50, 20], list(K[0][n("Place")])); ok("la case pas comprise est dite", bad == ["Fond : bleu"], bad)
    S = [T.span_of(q, A) for q in K]; ok("l'une après l'autre", all(b[0] == a[1] + 1 for a, b in zip(S, S[1:])), S); ok("dans l'ordre du temps", [q for _c, q in cp.copies(B, A)] == K); ok("les reflets les portent", [membres(q)["Titre"].data.body for q in K] == ["Table", "Lampe", "Chaise"])
    K2, bad = cp.remplit(C, B, li.lignes("Opacité;Titre\n5;Vase\n6;Pot"), "RANGS"); ok("les titres disent où va chaque colonne", [(q[n("Titre")], q[n("Opacité")]) for q in K2] == [("Vase", 5), ("Pot", 6)] and not bad, bad); w, h = comp.size_units(B)
    P = {(round(q.location.x / w, 2), round(q.location.y / h, 2)) for q in K2}; ok("rangées sans se toucher", len(P) == 2, P); ok("le conseil : petite, en rangs ; plein cadre, à la suite", cp.conseil(A, B) == "RANGS" and cp.conseil(A, A) == "SUITE")
    la = {q: tuple(q.location) for _c, q in cp.copies(B, A)}; neuves = cp.pose(C, B, 3, "RANGS"); M = [*la.values(), *(tuple(q.location) for q in neuves)]; ok("ni passer sur celles qui sont là", all(abs(a[0] - b[0]) > w * .99 or abs(a[1] - b[1]) > h * .99 for i, a in enumerate(M) if i >= len(la) for b in M[:i]) and all(tuple(q.location) == p for q, p in la.items()), M)
    va(B); ok("une compo ne se remplit pas d'elle-même", cp.remplit(C, B, [["x"]], "DESSUS") == (None, [])); va(A)
    f = autre(); ok("une police par son nom", cp.police(f.name) == f and cp.police("Police qui n'existe pas") is None)
    vrai, sysfonts._index = sysfonts._index, {"arial": [("regular", f.filepath, 1.2)]}; ok("sur une machine qui a Arial : un nom inconnu reste inconnu, Arial se trouve", cp.police("Police qui n'existe pas") is None and cp.police("Arial") == f, cp.police("Arial")); sysfonts._index = vrai
    im = D.images.new("motif", 8, 8); q = os.path.join(OUT, "motif.png"); im.filepath_raw = q; im.file_format = "PNG"; im.save(); D.images.remove(im); ok("une image par son fichier, à côté du tableau", cp.image("motif.png", OUT) is not None and cp.image("rien.png", OUT) is None)
def etagere():
    """Garder, poser dans un autre projet, ne pas l'apporter deux fois"""
    Z = os.path.join(OUT, "etagere"); os.makedirs(Z, exist_ok=True); [os.remove(os.path.join(Z, f)) for f in os.listdir(Z)]; modeles.dossier = lambda: Z        # l'étagère de l'essai, pas celle de la machine
    A = vide(); B = carte(); t = O["Titre"]; expo(B, (t, ex.TXT, None), nom="Titre"); D2 = D.scenes.new("Dedans"); comp.setup(D2, 100, 100, 25, 2, (0, 0, 0), "2D", 1); va(D2); lay("RECT", "Petit"); va(B); cl.place(C, D2); tri(); i = modeles.garde(B, "Étiquette de prix")
    L = modeles.tous(); ok("gardé", len(L) == 1 and L[0]["nom"] == "Étiquette de prix" and L[0]["taille"] == [480, 270] and L[0]["reglages"] == 1 and abs(L[0]["duree"] - 2) < 1e-6, L); ok("le projet n'a rien de plus", not any(s.use_fake_user for s in D.scenes))
    ok("même nom : remplacé", modeles.garde(B, "étiquette de prix") == i and len(modeles.tous()) == 1); modeles.nommer(i, "Prix"); ok("renommé", modeles.fiche(i)["nom"] == "Prix")
    va(A); k = modeles.pose(C, i); ok("déjà dans le projet : la même compo", k is not None and k["ak_cp"] == B and len([s for s in D.scenes if s.get("ak_compo")]) == 3)
    bpy.ops.wm.read_homefile(use_empty=False); globals().update(T=units.T(), C=bpy.context, D=bpy.data, O=bpy.data.objects); H = vide("Ailleurs"); H.frame_set(12); k = modeles.pose(C, i); s = k["ak_cp"] if k else None
    ok("un autre projet : la compo vient, avec celle qu'elle contient", s is not None and s.name == "Carte" and "Dedans" in D.scenes, [q.name for q in D.scenes]); ok("à la tête de lecture", T.span_of(k, H)[0] == 12, T.span_of(k, H)); ok("avec ses réglages", [e.nom for e in ex.listed(s)] == ["Titre"] and k["ak_rg1"] == "Bonjour", list(k.keys()))
    q = modeles.pose(C, i); met(q, s.ak_expose[0], "Autre"); ok("deux copies, une seule compo", q["ak_cp"] == s and len(D.scenes) == 3 and (membres(k)["Titre"].data.body, membres(q)["Titre"].data.body) == ("Bonjour", "Autre"), [z.name for z in D.scenes]); ok("la compo ouverte n'a pas changé", C.scene == H)
    va(s); ok("pas dans elle-même", modeles.pose(C, i) is None); va(H); modeles.ote(i); ok("retiré de l'étagère, gardé dans le projet", not modeles.tous() and s.name in D.scenes and not os.path.exists(modeles.fichier(i, ".blend")))
    with open(modeles.fichier("casse", ".json"), "w") as f: f.write("{")
    ok("une fiche abîmée ne gêne pas", modeles.tous() == []); os.remove(modeles.fichier("casse", ".json"))
AK_Q = os.environ.get("AK_Q") or os.environ.get("PARTIE")
for f in ([globals()[q] for q in AK_Q.split(",")] if AK_Q else (police, propose, texte, lot, etagere)): essai(f)      # une partie par Blender (liste.txt) : « etagere » rouvre un projet
