"""Doublure de SAM 2 : elle connaît d'avance la place du disque (FAUX_SAM2) et ne rend un masque que si le clic tombe dessus. Elle vérifie le chemin des images, des clics et des masques, pas la qualité d'un détourage"""
import json
import os
import numpy as np
import torch


class Doublure:
    def __init__(self, reglage, modele): self.v = json.loads(os.environ["FAUX_SAM2"]); assert reglage.startswith("configs/sam2.1/") and os.path.isfile(modele), (reglage, modele)

    def init_state(self, video_path, offload_video_to_cpu):
        self.n = sorted(int(q[:-4]) for q in os.listdir(video_path)); assert all(os.path.getsize(os.path.join(video_path, q)) > 500 for q in os.listdir(video_path))
        return {"video_width": self.v["w"], "video_height": self.v["h"]}

    def add_new_points_or_box(self, e, frame_idx, obj_id, points, labels):
        (x, y), (cx, cy) = points[0], self.v["centres"][self.n[frame_idx] - 1]
        self.bon = np.hypot(x - cx, y - cy) < self.v["r"] and labels[0] == 1

    def propagate_in_video(self, e, start_frame_idx, reverse):
        Y, X = np.mgrid[0:self.v["h"], 0:self.v["w"]] + .5
        for i in range(start_frame_idx, -1, -1) if reverse else range(start_frame_idx, len(self.n)):
            cx, cy = self.v["centres"][self.n[i] - 1]
            yield i, [1], ((self.v["r"] - np.hypot(X - cx, Y - cy)) * 4 if self.bon else np.full(X.shape, -9.0))[None, None].view(torch.T)


def build_sam2_video_predictor(reglage, modele, device): return Doublure(reglage, modele)
