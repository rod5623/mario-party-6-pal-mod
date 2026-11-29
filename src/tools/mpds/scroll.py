"""The view-board area of Bowser's Pinball Machine: the hidden mesh mbScrollInit takes.

The engine (InitScrollCol, 0x801718DC) reads the faces of the model's root object, which must be a mesh, and keeps
those with an edge no other face shares: the outer border bounds the view-board camera. MP7's Pagoda Peak area is
such a mesh, a grid of a few hundred triangles around its spaces. This one is a flat grid over the spaces' bounding
box plus MARGIN. Faces are wound counter-clockwise seen from above, and neighbours share vertex indices (the engine
compares indices, not positions).
"""
import math

from tools.lib import hsf_write

MARGIN = 600.0          # beyond the outermost spaces
CELL = 500.0            # largest grid cell side


def grid(low, high, cell=CELL):
    """Evenly spaced coordinates from low to high, no more than `cell` apart."""
    steps = max(1, math.ceil((high - low) / cell))
    return [low + (high - low) * i / steps for i in range(steps + 1)]


def scroll_mesh(positions, margin=MARGIN, cell=CELL):
    """HSF bytes of the area around `positions` ((x, y, z) of every space)."""
    xs = grid(min(p[0] for p in positions) - margin, max(p[0] for p in positions) + margin, cell)
    zs = grid(min(p[2] for p in positions) - margin, max(p[2] for p in positions) + margin, cell)
    mesh = hsf_write.Mesh([(x, 0.0, z) for z in zs for x in xs], [(255, 255, 255, 255)], [(0.0, 0.0)], [])
    for row in range(len(zs) - 1):
        for column in range(len(xs) - 1):
            a = row * len(xs) + column          # the cell's corner of lowest x and z
            b, c, d = a + len(xs), a + len(xs) + 1, a + 1
            for triangle in ((a, b, c), (a, c, d)):
                mesh.triangles.append((0, *((p, 0, 0) for p in triangle)))
    return hsf_write.write([hsf_write.Node("scroll", mesh=mesh)], [hsf_write.Material("scroll", nocull=True)], [],
                           "scroll")
