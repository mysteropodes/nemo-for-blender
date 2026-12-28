"""Les documents que le kit sait ouvrir, par extension"""


VECTOR = (".ai", ".ait", ".pdf", ".svg")
LAYERED = (".psd", ".psb")
OLD = (".eps",)
TIMED = (".fla",)                                       # plusieurs scènes animées : toujours de nouvelles compos (import_fla.py)
PLAYED = (".riv",)                                     # joués par leur propre moteur (rive_calque.py)
DOCS = VECTOR + LAYERED + OLD
