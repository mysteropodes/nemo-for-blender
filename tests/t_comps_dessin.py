"""Un dessin au crayon qui dépasse du cadre d'une compo posée est coupé à ce cadre, sans toucher à l'original ; et le panneau Projet tient au-delà de 32 compos"""
import os; os.environ["AK_Q"] = "vide"; exec(open(os.environ["AK_TESTS"] + "/t_comps.py").read())
from bl_ext.user_default.nemo_kit import reperes
from bl_ext.user_default.nemo_kit import comp_ui, paint
def trait(o, f, pts, r=.12):
    L = o.data.layers[0]; fr = next((q for q in L.frames if q.frame_number == f), None) or L.frames.new(f); fr.drawing.add_strokes([len(pts)]); s = fr.drawing.strokes[-1]
    for p, (x, y) in zip(s.points, pts): p.position, p.radius, p.opacity, p.vertex_color = (x, y, 0), r, 1, (1, .1, .1, 1)
def dessin():
    A = vide(); B = neuve("Dessinee", 240, 130); o = paint.new_layer(C, "Croquis"); trait(o, 1, [(-4 + i * .5, .3) for i in range(17)]); trait(o, 20, [(0, -3 + i * .5) for i in range(13)]); tri(); R1, R2 = px("cr1", 5), px("cr2", 25); va(A); k = cl.place(C, B); tri(); p, q = px("ch1", 5), px("ch2", 25)
    ok("l'original dessine bien", all((r[..., 0] > 200).sum() > 200 for r in (R1, R2)), [(r[..., 0] > 200).sum() for r in (R1, R2)])
    for n, a, r in (("premier dessin", p, R1), ("deuxième dessin", q, R2)):
        e = ecart(a[72:198, 122:358], r[2:128, 2:238]); b = a.copy(); b[69:201, 119:361] = 0; ok(n + " : même image dedans, rien dehors", e[1] == 0 and b[..., :3].max() <= 1, (e, b[..., :3].max()))
    m = membres(k)["Croquis"]; ok("les traits restent partagés", m.data == O["Croquis"].data); va(B); ok("l'original n'a pas changé", ecart(px("cr1b", 5), R1)[1] == 0 and "ak_cp_de" not in O["Croquis"]); va(A)
    trait(m, 1, [(-4 + i * .5, -.5) for i in range(17)]); m.data.update_tag(); a = px("ch3", 5); b = a.copy(); b[69:201, 119:361] = 0; ok("un trait ajouté dedans se voit, coupé lui aussi", (a[..., 0] > 200).sum() > (p[..., 0] > 200).sum() * 1.5 and b[..., :3].max() <= 1, ((a[..., 0] > 200).sum(), (p[..., 0] > 200).sum()))
    k.rotation_euler.z = .4; k.update_tag(); a = px("ch4", 5); n = (a[..., 0] > 200).sum(); ok("le cadre tourne avec elle", 0 < n < 3 * (p[..., 0] > 200).sum()); c = precomp.make(A, cl.free(A, k) or precomp.folder(k, A)) if False else None
def projet():
    vide(); L = [neuve(f"C{i:02}", 100, 60, 5) for i in range(40)]; va(L[0]); w = C.window_manager; S_ = [s for s in D.scenes if not reperes.backstage(s)]; i = S_.index(L[38]); T_ = []; vrai = comp_ui.bpy.ops.nemo_kit
    ok("la compo ouverte est cochée, seule", [sum(getattr(w, f"ak_a_poser{n or ''}")) for n in range(comp_ui.SETS)] == [1] + [0] * (comp_ui.SETS - 1)); va(L[38]); ok("au-delà de 32 aussi", w.ak_a_poser1[i - 32] and not any(w.ak_a_poser), (i, list(w.ak_a_poser1)[:12]))
def oublis():
    A = vide(); B = neuve("Avec"); lay("RECT", "R", s=.3); tri(); ok("compo simple : rien d'oublié", cl.left_out(B) == (False, False), cl.left_out(B)); L = D.objects.new("Lampe", D.lights.new("Lampe", "SUN")); B.collection.objects.link(L); ok("ses lumières", cl.left_out(B) == (False, True))
    B.camera.location.x = 1; C.view_layer.update(); a = cl.left_out(B); B.camera.location.x = 0; B.camera.keyframe_insert("location", frame=1); C.view_layer.update(); ok("sa caméra, décalée ou animée", a == (True, True) == cl.left_out(B), a); va(A); ok("elle se pose quand même", bpy.ops.nemo_kit.comp(do="PLACE", name="Avec") == {"FINISHED"} and len(cl.uses(A)) == 1)
def temps():
    from bl_ext.user_default.nemo_kit import gestures
    A = vide(); B = neuve("Dedans"); r = lay("RECT", "R", s=.3); lin(r, "location", (1, -1), (40, 1), i=0); tri(); va(A); f = lay("SOLID", "Fond", (.1, .1, .3), s=1); lin(f, "rotation_euler", (1, 0), (30, 1), i=2); k, q = cl.place(C, B, frame=1), cl.place(C, B, frame=21); tri(); A.frame_end = 90
    lit = lambda x, i: round(ft.image(x, i, A), 2); cle = lambda o: [round(z.co.x) for c in T.curves_of(o) for z in c.keyframe_points if c.data_path != ft.PATH]; gestures.time_offset(C, 10, 5); tri(); k, q = cl.uses(A)[-1::-1] if cl.uses(A)[0].ak_entree > 1 else cl.uses(A)
    ok("5 images ajoutées à 10 : le contenu garde ses clés", cle(O["R"]) == [1, 40], cle(O["R"])); ok("la compo déjà commencée garde sa vitesse", lit(k, 30) == 30, lit(k, 30)); ok("la suivante part 5 images plus tard, à la même vitesse", q.ak_entree == 26 and lit(q, 26) == 1 and lit(q, 40) == 15, (q.ak_entree, lit(q, 26), lit(q, 40))); ok("un calque ordinaire suit la règle habituelle", cle(O["Fond"]) == [1, 35], cle(O["Fond"]))
essai(dessin); essai(projet); essai(temps); essai(oublis); print("FIN")
