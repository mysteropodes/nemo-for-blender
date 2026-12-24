"""Dans le volet Effets : les groupes de réglages des effets longs, avec leur titre à replier"""
import bpy
from bpy.props import IntProperty, StringProperty
from . import fx_groupes as groupes, tl_data
from .fx_pile import stack

MORE = {"grains": ("cours",)}                           # groupes du volet seulement : les courbes de la vie d'un grain


def fold(o, i, g, all_=False):
    """Ouvre ou replie un groupe, dans le volet comme dans la timeline ; all_ : tous ceux de l'effet"""
    to = not groupes.folded(tl_data.plis(o), i, g)
    kind = next((k for n, k, _on in stack(o) if str(n) == str(i)), "")
    for k in (*(q[0] for q in groupes.GROUPS.get(kind, ())), *MORE.get(kind, ())) if all_ else (g,):
        tl_data.plie(o, [groupes.mark(i, k)], to != (k in groupes.SHUT))


class AK_OT_fx_group(bpy.types.Operator):
    "Ouvrir ou replier ce groupe. Avec Cmd ou Ctrl : tous les groupes"
    bl_idname = "nemo_kit.fx_group"
    bl_label = "Ouvrir ou replier"
    i: IntProperty()
    group: StringProperty()

    def invoke(self, context, event):
        o = context.object
        if o and any(n == self.i for n, _k, _on in stack(o)):
            fold(o, self.i, self.group, event.oskey or event.ctrl)
        return {"FINISHED"}


def title(c, o, i, g, text):
    """Le titre d'un groupe → est-il ouvert ?"""
    shut = groupes.folded(tl_data.plis(o), i, g)
    r = c.row(align=True)
    r.alignment = "LEFT"
    b = r.operator("nemo_kit.fx_group", text=text, icon="RIGHTARROW" if shut else "DOWNARROW_HLT", emboss=False)
    b.i, b.group = i, g
    return not shut


def draw(c, o, i, kind, shown, lines, before=None, after=None):
    """shown : les réglages utiles en ce moment ; lines([réglages]) dessine leurs lignes ; before et after(groupe) : ce qu'un effet ajoute avant le contenu d'un groupe ouvert, et après le groupe"""
    for g, text, _open, L in groupes.GROUPS[kind]:
        mine = [q for q in L if q in shown]
        if not mine:
            continue
        c.separator(factor=.4)
        if title(c, o, i, g, text):
            if before:
                before(g)
            lines(mine)
        if after:
            after(g)


classes = (AK_OT_fx_group,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
