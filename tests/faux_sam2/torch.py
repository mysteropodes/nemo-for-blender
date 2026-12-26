"""Doublure de PyTorch pour l'essai du détourage (t_roto_auto) : juste ce que roto_sam2.py lui demande. Le vrai n'est pas là"""
import contextlib
import os
import sys
import numpy as np

if os.environ["FAUX_SAM2"] == "panne":
    sys.exit("modèle illisible")


class cuda:
    is_available = staticmethod(lambda: False)


class backends:
    class mps:
        is_available = staticmethod(lambda: False)


inference_mode = contextlib.nullcontext


class T(np.ndarray):
    def byte(self): return self.astype(np.uint8).view(T)
    def cpu(self): return self
    def numpy(self): return np.asarray(self)


def sigmoid(a): return (1 / (1 + np.exp(-np.asarray(a)))).view(T)
