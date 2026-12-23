import numpy as np, trimesh
def zsplit(m, z0):
    """Split every face crossing z=z0, sharing new vertices per edge (stays watertight). Returns mesh, parent face index."""
    V = np.asarray(m.vertices, float); F = np.asarray(m.faces)
    s = V[:, 2] - z0
    assert np.abs(s).min() > 1e-7, "vertex on the cut plane; nudge z0"
    side = s > 0; fs = side[F]; cross = fs.any(1) & ~fs.all(1)
    newV = [V]; nv = len(V); emap = {}
    def ev(a, b):
        nonlocal nv
        k = (a, b) if a < b else (b, a)
        if k not in emap:
            t = s[a] / (s[a] - s[b]); newV.append((V[a] + t * (V[b] - V[a]))[None]); emap[k] = nv; nv += 1
        return emap[k]
    outF = [F[~cross]]; par = [np.flatnonzero(~cross)]; add = []; addp = []
    for fi in np.flatnonzero(cross):
        f = F[fi]; sd = fs[fi]
        k = [i for i in range(3) if sd[i] != sd[(i + 1) % 3] and sd[i] != sd[(i + 2) % 3]][0]   # the lone vertex
        a, b, c = f[k], f[(k + 1) % 3], f[(k + 2) % 3]
        ab, ac = ev(a, b), ev(a, c)
        add += [[a, ab, ac], [ab, b, c], [ab, c, ac]]; addp += [fi] * 3
    out = trimesh.Trimesh(np.concatenate(newV), np.r_[np.concatenate(outF), np.array(add, int).reshape(-1, 3)], process=False)
    return out, np.r_[np.concatenate(par), np.array(addp, int)]
if __name__ == "__main__":
    import sys   # usage: python zsplit.py mesh.stl z0 [out.stl]
    new = trimesh.load(sys.argv[1], process=False)
    o, p = zsplit(new, float(sys.argv[2]))
    if len(sys.argv) > 3: o.export(sys.argv[3]); print("faces", len(new.faces), "->", len(o.faces), "watertight", o.is_watertight, "vol", round(new.volume, 2), round(o.volume, 2))
