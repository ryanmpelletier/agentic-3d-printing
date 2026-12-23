# v18 base colouring: v17 per-facet colours + crisp black detail from the game texture on chosen facets,
# written in the U1 slot order (1 red, 2 gunmetal, 3 light grey, 4 black)
exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- arch")[0])
OUT = "/exports/designs/cortex_afus/v018_test"; os.makedirs(OUT, exist_ok=True)
DETAIL_FACETS = [483, 486, 347,   # buttress slopes: rounded panel line + bolt dots
                 482, 485, 346]   # buttress fronts: 3 slots
MIN_AREA = 0.5                    # mm^2; smaller black islands are scratches
dI = tree.query(fcb)[1]
blk_px = classify(C[dI]) == BLK
near = np.isin(fid[TID[dI]], DETAIL_FACETS) & (db < 1.5)
det = near & blk_px
adj = base.face_adjacency; e = adj[det[adj[:, 0]] & det[adj[:, 1]]]
comps = trimesh.graph.connected_components(e, nodes=np.flatnonzero(det), min_len=1)
A = base.area_faces; kept = 0
for c in comps:
    if A[c].sum() < MIN_AREA: det[c] = False
    else: kept += 1
print("detail faces", det.sum(), "islands kept", kept, "of", len(comps))
lb[det] = BLK
# U1 slot order: RED->1, GUN->2, SIL->3, BLK->4
perm = np.array([3, 1, 2, 0])            # old label (BLK,GUN,SIL,RED) -> new label index
PAL_U1 = ["#E72F1D", "#45484d", "#8C9099", "#080A0D"]
lu = perm[lb]
np.save(f"{OUT}/.labels_base_u1.npy", lu)
bar.write_painted_3mf(base, lu, PAL_U1, f"{OUT}/cortex_afus_v18_base_color_u1.3mf", "cortex_afus_v18_base")
D = "designs/cortex_afus/v018_test"
def shoot(mesh, lab, name, deg, view="+y"):
    m = mesh.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(m, lab, PAL_U1, f"{OUT}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": view, "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
shoot(base, lu, "v18_base_front", 0)
# close-up of the buttress at 90 deg (faces +y), turned a little so slope and front both show
keep = np.linalg.norm(fcb[:, :2] - [0, 58], axis=1) < 26
sub = base.submesh([np.flatnonzero(keep)], append=True)
shoot(sub, lu[keep], "v18_buttress", 180 + 25)
