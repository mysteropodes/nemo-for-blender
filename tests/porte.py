"""Pour les essais du partage qui ne parlent pas de la porte : l'option est allumée, et l'hôte laisse entrer tout le monde, comme s'il cliquait. t_partage_porte.py essaie la porte elle-même"""
from bl_ext.user_default.nemo_kit import partage_code, partage_entree, remarques_ui
remarques_ui.prefs().partage = True
from bl_ext.user_default.nemo_kit import partage_messages
_vrai = partage_entree.montre
def _montre(s, n, *a):
    _vrai(s, n, *a); partage_entree.accepte(s, n)
partage_messages.SUITE["cle"] = _montre
_A = b"a" * 16
def salut(nom):
    """Les deux messages de qui frappe : (se présenter, montrer son tirage)"""
    import bpy
    return {"t": "salut", "nom": nom, "blender": list(bpy.app.version[:2]), "protocole": partage_messages.PROTOCOLE, "gage": partage_code.gage(_A)}, {"t": "cle", "a": _A.hex()}
