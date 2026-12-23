"""Chaque bouton à plusieurs rôles donne son info-bulle, sans erreur"""
import bpy, sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
import bl_ext.user_default.nemo_kit as N
compo(400, 300); bpy.ops.nemo_kit.add_layer(kind="RECT"); vus, faux = 0, []
for m in N.MODULES:
    for c in vars(m).values():
        if not (isinstance(c, type) and issubclass(c, bpy.types.Operator) and "description" in vars(c) and c.is_registered): continue
        a, b = c.bl_idname.split("."); t = getattr(getattr(bpy.ops, a), b).get_rna_type()
        for q in t.properties:
            if q.type != "ENUM" or not len(q.enum_items): continue
            for e in q.enum_items:
                w = bpy.context.window_manager.operator_properties_last(c.bl_idname)
                try:
                    setattr(w, q.identifier, {e.identifier} if q.is_enum_flag else e.identifier); d = c.description(bpy.context, w); vus += 1
                    if d is not None and not isinstance(d, str): faux.append((c.bl_idname, e.identifier, d))
                except Exception as x: faux.append((c.bl_idname, e.identifier, repr(x)[:80]))
ok("info-bulles", vus > 80 and not faux, (vus, faux[:12])); print("FIN")
