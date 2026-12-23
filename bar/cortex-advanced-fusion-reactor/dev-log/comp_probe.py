exec(open("/exports/designs/.dev/paint4.py").read().split("def tex_labels")[0])
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
adj = gm.face_adjacency; N = len(gm.faces)
nc, comp = connected_components(coo_matrix((np.ones(len(adj)), (adj[:, 0], adj[:, 1])), shape=(N, N)), directed=False)
np.save("/exports/designs/.dev/game_comp.npy", comp)
A = gm.area_faces; tc = gm.triangles_center
rows = []
for c in range(nc):
    f = comp == c; v = tc[f]; r = np.linalg.norm(v[:, :2], 1)
    lab = np.bincount(FACE_LAB[fid[f]], weights=A[f], minlength=4)
    rows.append((c, f.sum(), round(A[f].sum()), np.round(v[:, 2].min(), 1), np.round(v[:, 2].max(), 1), np.round(r.min(), 1), np.round(r.max(), 1),
                 round(np.degrees(np.arctan2(v[:, 1].mean(), v[:, 0].mean()))), "BGSR=" + ",".join(str(int(x)) for x in lab)))
rows.sort(key=lambda x: -x[2])
print("components", nc)
for r_ in rows: print(*r_)
