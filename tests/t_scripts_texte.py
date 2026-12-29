"""Un animateur de texte posé par un script bouge vraiment les lettres ; un réglage que le calque ne montre pas se note, sans arrêter le script"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, scripts, text_lu
C = bpy.context; compo(480, 270); N = bpy.ops.nemo_kit
def joue(code):
    r = scripts.launch("Essai", code=code); return r
def vu(f): sc.frame_set(f); p = f"{os.environ['AK_OUT']}/st_{f}.png"; sc.render.filepath = p; bpy.ops.render.render(write_still=True); i = bpy.data.images.load(p); v = np.array(i.pixels[:]).reshape(270, 480, 4)[..., :3].max(2); bpy.data.images.remove(i); return v
N.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = "NEMO"
A = 'var l=app.project.activeItem.layer(1);'
r = joue(A + '''var a=l.property("ADBE Text Properties").property("ADBE Text Animators").addProperty("ADBE Text Animator"), p=a.property("ADBE Text Animator Properties");
$.writeln(p.numProperties);p.addProperty("ADBE Text Position 3D").setValue([0,120,0]);p.addProperty("ADBE Text Opacity").setValue(0);$.writeln(p.numProperties);
var s=a.property("ADBE Text Selectors").addProperty("ADBE Text Selector").property("ADBE Text Percent Start");s.setValueAtTime(0,0);s.setValueAtTime(1,100);''')
i = fx_pile.stack(o)[0][0]; ok("le script va au bout", not r.err and r.log[-2:] == ["0", "2"], (r.err, r.log)); ok("les propriétés posées sont dans la liste de l'animateur", set(text_lu.used(o, i)) == {"t_x", "t_y", "t_opacite"}, text_lu.used(o, i))
a, b, c = vu(0), vu(12), vu(sc.render.fps + 1); ok("les lettres arrivent une à une", a.max() < .1 and c.max() > .8 and 100 < (b > .5).sum() < (c > .5).sum() * .9, [(v > .5).sum() for v in (a, b, c)])
r = joue(A + 'var p=l.text.animators.property(1).property("ADBE Text Animator Properties");$.writeln(p.numProperties);$.writeln(p.property("ADBE Text Rotation").value);$.writeln(p.numProperties);p.addProperty("ADBE Text Opacity").setValue(50);$.writeln(p.numProperties)')
ok("relu par un autre script : les siennes seulement ; en regarder une ne la pose pas", not r.err and r.log[-4:] == ["2", "0", "2", "2"] and set(text_lu.used(o, i)) == {"t_x", "t_y", "t_opacite"}, (r.err, r.log)); ok("et la valeur change", o[fx_pile.prop(i, "t_opacite")] == 50)
r = joue(A + 'var a=l.text.animators.addProperty("ADBE Text Animator"),p=a.property("ADBE Text Animator Properties");p.addProperty("ADBE Text Position 3D").setValue([10,0,400]);p.addProperty("ADBE Text Rotation X").setValue(30);p.addProperty("ADBE Text Rotation Y").setValue(-45);p.addProperty("ADBE Text Blur").setValue([12,12]);$.writeln(p.property("ADBE Text Position 3D").value[2]);a.remove()')
ok("lettres en 3D et floues : posées, relues", not r.err and r.log[-1:] == ["400"], (r.err, r.log))
N.add_layer(kind="RECT", color=(1, 0, 0)); q = C.object
r = joue('var l=app.project.activeItem.selectedLayers[0],e=l.Effects.addProperty("ADBE Glo2");e.property("Glow Radius").setValue(33);e.property("Glow Threshold").setValue(20);e.property("Glow Intensity").setValue(2);$.writeln("fini "+e.property("Rien du tout"))')
i = next(i for i, k, _n in fx_pile.stack(q) if k == "glow"); ok("Lueur sur une forme : le seuil est noté, le script continue", not r.err and r.log[-1:] == ["fini null"] and q[fx_pile.prop(i, "rayon")] == 33 and q[fx_pile.prop(i, "seuil")] == 60, (r.err, r.log, dict(q)))
# ----- la taille d'un script est celle du corps, comme dans After ; la police se trouve même si rien ne l'a encore chargée
from bl_ext.user_default.nemo_kit import sysfonts; from bl_ext.user_default.nemo_kit.comp import PX
L = [sysfonts.sfnt(os.path.join(d, f))[3] for r_ in sysfonts.ROOTS for d, _s, F_ in os.walk(os.path.expanduser(r_)) for f in F_ if f in ("Arial.ttf", "arial.ttf", "LiberationSans-Regular.ttf")][:1]
if not L: print("A PART la taille en Arial | ni Arial ni Liberation Sans sur cette machine", flush=True)
else:
    [bpy.data.fonts.remove(f) for f in list(bpy.data.fonts) if f.users == 0]
    r = joue('var l=app.project.activeItem.layers.addText("H"),p=l.property("Source Text"),t=p.value;t.fontSize=100;t.font="%s";t.tracking=100;p.setValue(t);var q=p.value;$.writeln(q.font+" "+Math.round(q.fontSize)+" "+Math.round(q.tracking));l.name="Corps";' % L[0])
    q = bpy.data.objects["Corps"]; C.view_layer.update(); haut = q.dimensions.y * PX
    ok("la police se charge toute seule", sysfonts.key(sysfonts.sfnt(bpy.path.abspath(q.data.font.filepath))[3]) == sysfonts.key(L[0]) and r.log[-1:] == [L[0] + " 100 100"], (q.data.font.filepath, r.log, r.err)); ok("100 points : une capitale de 69 à 72 pixels", 68 < haut < 73, haut)
    z = lambda: [v[1] * PX for v in q.bound_box]; ok("la position du calque est sur la ligne d'écriture", abs(min(z())) < 1 and max(z()) > 60, (min(z()), max(z())))
    q.data.body = "H\nH"; C.view_layer.update(); ok("à deux lignes, sur la première", 60 < max(z()) < 75 and min(z()) < -60, (min(z()), max(z())))
    q.data.body = "HH"; C.view_layer.update(); a = q.dimensions.x; q.data.space_character = 1; C.view_layer.update(); ok("une approche de 100 : un dixième du corps", abs((a - q.dimensions.x) * PX - 10) < .3, (a - q.dimensions.x) * PX)
    avant = q.data.size; r = joue('var l=app.project.activeItem.layer("Corps"),p=l.property("Source Text"),t=p.value;t.text="autre";p.setValue(t);t=p.value;t.font="PoliceQuiNexistePas";p.setValue(t);'); ok("une police absente se note, le texte garde la sienne et sa taille", not r.err and abs(q.data.size - avant) < 1e-5 and "PoliceQuiNexistePas" in str(vars(r)), (r.err, q.data.size, avant))
print("FIN")
