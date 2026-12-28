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
N.add_layer(kind="RECT", color=(1, 0, 0)); q = C.object
r = joue('var l=app.project.activeItem.selectedLayers[0],e=l.Effects.addProperty("ADBE Glo2");e.property("Glow Radius").setValue(33);e.property("Glow Threshold").setValue(20);e.property("Glow Intensity").setValue(2);$.writeln("fini "+e.property("Rien du tout"))')
i = next(i for i, k, _n in fx_pile.stack(q) if k == "glow"); ok("Lueur sur une forme : le seuil est noté, le script continue", not r.err and r.log[-1:] == ["fini null"] and q[fx_pile.prop(i, "rayon")] == 33 and q[fx_pile.prop(i, "seuil")] == 60, (r.err, r.log, dict(q)))
print("FIN")
