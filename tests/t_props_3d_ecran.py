"""Un calque 3D dans Propriétés : position, échelle et rotation lisibles en entier"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
def monte():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.nemo_kit.layer_3d()
    o = bpy.context.object; o.ak_scale_free = True; o.ak_sx, o.ak_sy, o.ak_sz = 125.5, 100, 87.5; o.ak_x, o.ak_y, o.ak_z = 1234, 567, -890; o.ak_rx, o.ak_ry, o.ak_r = 12, 345, 270
deroule([esc, monte, rien, rien, shot("un"), rien, shot("props"), lambda: ok("trois échelles réglées", [round(getattr(bpy.context.object, k), 1) for k in ("ak_sx", "ak_sy", "ak_sz")] == [125.5, 100, 87.5])])
