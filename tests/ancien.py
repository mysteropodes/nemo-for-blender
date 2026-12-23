"""Fabrique un projet d'avant la 0.7 à partir d'un projet d'aujourd'hui.   (renomme : laisser)
Ce fichier ne contient rien d'AE Timeline : il pose seulement, sous leurs anciens noms, les données que les projets de la 0.6 contiennent."""
import re
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, IntProperty, StringProperty
from bl_ext.user_default.nemo_kit import tl_data, tl_reprise, tl_vue
OLD = "ae_timeline_"
BACK = {v: k for k, v in tl_reprise.DATA.items()}
P = {bpy.types.Object: dict(use_range=BoolProperty(), order=IntProperty(), color=FloatVectorProperty(size=3, subtype="COLOR"), color_set=BoolProperty(), enabled=BoolProperty(default=True), reveal=StringProperty(),
                            split=StringProperty(), bones_open=BoolProperty(), bones_list=BoolProperty(default=True), **{"in": IntProperty(default=1), "out": IntProperty(default=250)}),
     bpy.types.Collection: dict(open=BoolProperty(default=True)),
     bpy.types.Scene: dict(show_bars=BoolProperty(), scroll=IntProperty(min=0), filter=EnumProperty(items=[("ALL", "Tout", ""), ("ANIM", "Animés", "")]))}


def words(s):
    for new in tl_data.READ: s = s.replace(f'["{new}"]', OLD + BACK[new])      # aujourd'hui données personnalisées, alors propriétés déclarées
    for new, old in sorted(BACK.items(), key=lambda q: -len(q[0])):
        s = re.sub(r"\b" + new + r"\b", OLD + old, s)
    return s.replace("AK_Opacite", "AE_Timeline_Opacity")


def _drivers(b):
    ad = getattr(b, "animation_data", None)
    for d in ad.drivers if ad else ():
        d.data_path = words(d.data_path)
        for v in d.driver.variables:
            for q in v.targets: q.data_path = words(q.data_path)


def _nodes(t):
    for n in t.nodes if t else ():
        n.name, n.label = words(n.name), words(n.label)
        if hasattr(n, "attribute_name"): n.attribute_name = words(n.attribute_name)
        for i in n.inputs:
            if i.type == "STRING": i.default_value = words(i.default_value)
    if t: _drivers(t)


def age(path, filtre="ANIM"):
    """Remet tout le projet sous les anciens noms et l'enregistre"""
    D = bpy.data
    for f in (tl_vue._frame,):                          # le kit ne doit plus rien reposer
        bpy.app.handlers.frame_change_pre.remove(f)
    for cls, L in P.items():
        for k, v in L.items(): setattr(cls, OLD + k, v)
    with tl_data.quiet():
        for kind, blocks in ((tl_data.OBJECT, D.objects), (tl_data.COLLECTION, D.collections), (tl_data.SCENE, D.scenes)):
            for b in blocks:
                for new in kind:
                    if new in BACK and (new in b if new in tl_data.READ else b.is_property_set(new)):
                        v = getattr(b, new); setattr(b, OLD + BACK[new], words(v) if isinstance(v, str) else v)
                        if new in tl_data.READ: del b[new]
                        else: b.property_unset(new)
                for new in ("ak_opacite", "ak_eclipse", "ak_aspect"):
                    if new in b:
                        b[OLD + BACK[new]] = 1 if new == "ak_eclipse" else b[new]; del b[new]
                if tl_reprise.MARK in b: del b[tl_reprise.MARK]
        for s in D.scenes: s.ae_timeline_filter = filtre
    for a in D.actions:
        for lay in a.layers:
            for st in lay.strips:
                for bag in st.channelbags:
                    for fc in bag.fcurves: fc.data_path = words(fc.data_path)
    for kind in tl_reprise.BLOCKS:
        for b in getattr(D, kind, ()):
            _drivers(b)
            _nodes(b if kind == "node_groups" else getattr(b, "node_tree", None) if kind != "scenes" else None)
            for k in list(b.keys()):
                if k.startswith("ak_") and isinstance(b[k], str): b[k] = words(b[k])
    for cls, L in P.items():                            # AE Timeline s'en va : ses valeurs restent dans les données internes
        for k in L: delattr(cls, OLD + k)
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
