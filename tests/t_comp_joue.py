"""Sans fenêtre : les lectures d'une compo posée (une fois, boucle, aller-retour, envers, une image), sa vitesse, sa plage, son décalage ; le rendu suit, même sans l'extension."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.path.join(os.environ["AK_TESTS"], "t_comps.py")).read().split("\nfor f in ([globals()")[0])
from bl_ext.user_default.nemo_kit import comp_joue as j
A = vide(); B = logo(n=20); ref = {f: px(f"joue_ref{f}", f) for f in (1, 7, 14, 20)}; va(A); A.frame_end = 100
k = cl.place(C, B); tri()
lit = lambda f: round(temps_lecture.image(k, f, A), 2)
suite = lambda a, b: [lit(f) for f in range(a, b + 1)]
def vrai(f): A.frame_set(f); return round(k.evaluated_get(C.evaluated_depsgraph_get())[temps_lecture.NOW], 2)
k.ak_joue_mode = "1"; ok("boucle : 1 à 20, puis 1", suite(1, 41) == [*range(1, 21), *range(1, 21), 1], suite(18, 23)); ok("elle dure jusqu'au bout", T.span_of(k, A)[1] == 100, T.span_of(k, A))
ok("Blender lit pareil", all(vrai(f) == lit(f) for f in (1, 20, 21, 40, 41, 87, 100)))
r = {f: ecart(px(f"joue{f}", 60 + f), ref[f]) for f in ref}; ok("quatrième tour : même image que l'origine", all(v[1] == 0 for v in r.values()), r)
k.ak_joue_decale = 5; ok("décalée de 5", suite(1, 17) == [*range(6, 21), 1, 2], suite(1, 17)); k.ak_joue_decale = 0
k.ak_joue_mode = "2"; ok("aller-retour : chaque bout une fois", suite(1, 40) == [*range(1, 21), *range(19, 0, -1), 2], suite(18, 24))
k.ak_joue_tours = 2; ok("deux tours", T.span_of(k, A) == (1, 76), T.span_of(k, A)); k.ak_joue_tours = 0
k.ak_joue_mode = "3"; ok("à l'envers", suite(1, 20) == [*range(20, 0, -1)], suite(1, 20))
k.ak_joue_mode = "4"; k.ak_joue_de = 7; ok("une seule image", set(suite(1, 100)) == {7}); r = ecart(px("joue_fixe", 44), ref[7]); ok("image 7 au rendu", r[1] == 0, r)
T.pick(C, [k]); A.frame_set(1); bpy.ops.nemo_kit.comp_images(); A.frame_set(30); k.ak_joue_de = 14; A.frame_set(50); k.ak_joue_de = 2; ok("l'image change aux clés et tient entre elles", [lit(f) for f in (1, 29, 30, 49, 50, 90)] == [7, 7, 14, 14, 2, 2], [lit(f) for f in (1, 29, 30, 49, 50, 90)])
A.frame_set(30); bpy.ops.nemo_kit.comp_images(); ok("chronomètre coupé : l'image montrée reste", set(suite(1, 100)) == {14}); k.ak_joue_de = 7
k.ak_joue_mode = "1"; k.ak_joue_a = 12; T.set_span(k, 1, 60); k.ak_joue_vitesse = 100; ok("une barre raccourcie le reste", T.span_of(k, A) == (1, 60), T.span_of(k, A))
ok("de 7 à 12 en boucle", suite(1, 13) == [7, 8, 9, 10, 11, 12] * 2 + [7], suite(1, 13))
k.ak_joue_vitesse = 200; ok("deux fois plus vite", suite(1, 7) == [7, 9, 11, 7, 9, 11, 7], suite(1, 7)); k.ak_joue_vitesse = 50; ok("deux fois plus lent", suite(1, 13)[::2] == [7, 8, 9, 10, 11, 12, 7], suite(1, 13))
k.ak_joue_vitesse = 70; n = round(6 / .7); ok("à 70 % la boucle ne glisse pas", all(abs(lit(f) - lit(f + n * 9)) < .01 for f in range(1, n)))
k.ak_joue_vitesse, k.ak_joue_de, k.ak_joue_a = 100, 1, 20; k.ak_joue_mode = "0"; ok("une fois, puis la dernière image", suite(1, 20) == [*range(1, 21)] and lit(60) == 20, lit(60))
q = cl.place(C, B, frame=5); tri(); q.ak_joue_mode = "1"; q.ak_joue_decale = 9; ok("deux usages, deux lectures", round(temps_lecture.image(q, 5, A), 2) == 10 and lit(5) == 5); precomp.folder(q, A).ak_hide = True
k.ak_joue_mode = "1"; tri(); k["ak_joue_essai"] = 1; T.pick(C, [k]); avant = px("joue_sans", 47); f = os.path.join(OUT, "joue.blend"); bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
bpy.ops.nemo_kit.comp_lecture(); ok("lecture ordinaire retrouvée", j.STATE not in k and temps_lecture.neutral(k, A) and T.span_of(k, A) == (1, 20), T.span_of(k, A))
import subprocess
code = f"import bpy;s=bpy.context.scene;s.frame_set(47);s.render.filepath={os.path.join(OUT, 'joue_nu.png')!r};bpy.ops.render.render(write_still=True)"
subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", *__import__("carte").pareille(), f, "--python-expr", code], capture_output=True, timeout=200)
i = D.images.load(os.path.join(OUT, "joue_nu.png")); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a)
r = ecart(np.round(a.reshape(avant.shape) * 255), avant); ok("sans l'extension : même image", r[1] == 0, r)
