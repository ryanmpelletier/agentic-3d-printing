# v18 colouring (U1: 1 red, 2 gunmetal, 3 light grey, 4 black)
#  base: engraved buttress detail (detail_cut.py) black; bowl black except red rim; platform black, letters light grey
#  arch: cables light grey; blocks, panels, crown body gunmetal; panel slots black; crown top red frame + black floor
exec(open("/exports/designs/.dev/c6_detail_cut.py").read())
comp = np.load("/exports/designs/.dev/game_comp.npy")
BOWL = 10; HEX = 11; CABLES = set(range(48, 57)); CROWN_TOP = 31
BLOCKS = {17, 19, 21, 24, 26, 28, 32, 40, 42, 18, 20, 22, 25, 27, 29, 33, 41, 43, 30}
gcb = comp[TID[dI]]
lb2 = lb.copy()
lb2[(gcb == BOWL) & (db < 2.5 * K) & (lb != RED)] = BLK
hexp = (gcb == HEX) & (db < 2.5 * K); print('hex pedestal faces', hexp.sum(), 'z', np.round(np.percentile(fcb[hexp, 2], [0, 100]), 1)); lb2[hexp] = BLK
plat = fcb[:, 2] < PLAT + 0.05
zl0, zl1 = np.percentile(fcb[letter, 2], [0.5, 99.5]) if letter.any() else (1e9, -1e9)                                       # text band (keeps the jack hole out)
letter2 = band & (dd > 0.25) & (dd < 1.5) & (fcb[:, 2] > zl0 - 0.3) & (fcb[:, 2] < zl1 + 0.3)   # any wall angle (Y diagonals)
jx = np.radians(330); jack = (np.abs(((np.degrees(np.arctan2(fcb[:, 1], fcb[:, 0])) - 330 + 180) % 360) - 180) < 8)   # face 7 (plug hole, no text)
print('letters near the jack face', (letter2 & jack).sum()); letter2 &= ~jack
print('letter faces', letter.sum(), '->', letter2.sum(), 'z', np.round(np.percentile(fcb[letter2, 2], [0, 100]), 2) if letter2.any() else '-')
lb2[plat] = BLK; lb2[letter2] = SIL
def map_faces(newm, oldm, mask):
    out = np.full(len(newm.faces), -1); c = newm.triangles_center; ot = cKDTree(oldm.triangles_center)
    idx = np.flatnonzero(mask); _, cand = ot.query(c[idx], k=12)
    T = oldm.triangles; best = np.full(len(idx), np.inf)
    for j in range(cand.shape[1]):
        t = T[cand[:, j]]; w = trimesh.triangles.points_to_barycentric(t, c[idx])
        dpl = np.abs(((c[idx] - t[:, 0]) * oldm.face_normals[cand[:, j]]).sum(1))
        bad = np.clip(-w.min(1), 0, None) + dpl * 10
        upd = bad < best; best[upd] = bad[upd]; out[idx[upd]] = cand[upd, j]
    print("face map: worst", round(float(best.max()), 4), "p99", round(float(np.percentile(best, 99)), 5))
    return out
fmap = map_faces(new, base, tri_src)
labs = np.where(tri_src, lb2[np.clip(fmap, 0, None)], BLK)
# ---- arch (assembled frame, +10 raise undone for the texture lookup)
arch = trimesh.load("/exports/designs/.dev/c6_arch_slots_assembled.stl"); arch.apply_translation([0, 0, PLAT - 28])
fca = arch.triangles_center; na = arch.face_normals
z = fca[:, 2].copy(); zu = z
da, ia = tree.query(np.c_[fca[:, :2], zu]); gca = comp[TID[ia]]
la = np.full(len(fca), SIL)
la[np.isin(gca, list(BLOCKS))] = GUN
top = gca == CROWN_TOP; tl = FACE_LAB[fid[TID[ia]]]
la[top] = np.where(tl[top] == RED, RED, np.where(tl[top] == BLK, BLK, GUN))
la = bar._smooth_labels(arch, la, 2)
panels = json.load(open("/exports/designs/.dev/c6_arch_panels.json"))
slot = np.zeros(len(fca), bool)
for p_ in panels:
    c_, u, v, n = (np.array(p_[k]) for k in "cuvn"); c_ = c_ + [0, 0, PLAT - 28]
    rel = fca - c_; sl = min(5.6 * K, p_["h"] - 2.4 * K); ru = rel @ u
    inb = (rel @ n < -0.05) & (rel @ n > -1.25) & (np.abs(rel @ v) < sl / 2 + 0.05)
    slot |= inb & (np.min(np.abs(ru[:, None] - np.array([-3.5, 0, 3.5]) * K), axis=1) < 1.05 * K)
la[slot] = BLK
rr = np.linalg.norm(fca[:, :2], axis=1); crown = zu > (140 - 14) * K + PLAT
rmin_red = rr[crown & (la == RED) & (na[:, 2] > 0.9)].min() if (crown & (la == RED) & (na[:, 2] > 0.9)).any() else 0
floor = crown & (na[:, 2] > 0.9) & (la != RED) & (rr < rmin_red + 0.05)
print("crown floor faces", floor.sum(), "r <", round(float(rmin_red), 2), "z", np.round(np.percentile(fca[floor, 2], [0, 100]), 2) if floor.any() else None)
la[floor] = BLK
PFX = os.environ.get("C6_PFX", "c6v2")
perm = np.array([3, 1, 2, 0]); PAL_U1 = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
ub, ua = perm[labs], perm[la]
for nm, lab in (("base", ub), ("arch", ua)):
    print(nm, {["red", "gun", "lgrey", "black"][i]: round(float((lab == i).mean()), 3) for i in range(4)})
np.save(f"{OUT}/.labels_base_u1.npy", ub); np.save(f"{OUT}/.labels_arch_u1.npy", ua)
bar.write_painted_3mf(new, ub, PAL_U1, f"{OUT}/{os.environ.get("C6_NAME", "cortex_afus_6in_v2")}_base_color_u1.3mf", os.environ.get("C6_NAME", "cortex_afus_6in_v2") + "_base")
ap = arch.copy(); ap.apply_transform(R(np.pi, [1, 0, 0])); ap.apply_translation([0, 0, -ap.bounds[0][2]])
bar.write_painted_3mf(ap, ua, PAL_U1, f"{OUT}/{os.environ.get("C6_NAME", "cortex_afus_6in_v2")}_arch_color_u1.3mf", os.environ.get("C6_NAME", "cortex_afus_6in_v2") + "_arch")
# ---- renders
D = OUT.replace("/exports/", "")
def shoot(mesh, lab, name, deg, pal=PAL_U1):
    m = mesh.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(m, lab, pal, f"{OUT}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
globe = trimesh.creation.icosphere(subdivisions=4, radius=76.2); globe.apply_translation([0, 0, 155.9 + PLAT])
shoot(trimesh.util.concatenate([new, arch, globe]), np.r_[ub, ua, np.full(len(globe.faces), 4)], PFX + "_assembled", 20, PAL_U1 + ["#ff6040"])
shoot(new, ub, PFX + "_base", 20)
shoot(new, ub, PFX + "_xside", -60)
# close-up: buttress at +y, cut out as a closed solid
box = mf.Manifold.cube((52 * K, 40 * K, 70 * K)).translate((-26 * K, 36 * K, 0))
cm = mf.Manifold(mf.Mesh(vert_properties=np.asarray(new.vertices, np.float32), tri_verts=np.asarray(new.faces, np.uint32))).as_original()
cid = cm.original_id(); cc = (cm ^ box).to_mesh()
cf = np.asarray(cc.face_id); ri = np.asarray(cc.run_original_id); rx = np.asarray(cc.run_index); own = np.zeros(len(cf), bool)
for r in range(len(ri)):
    if ri[r] == cid: own[rx[r] // 3:rx[r + 1] // 3] = True
sub = trimesh.Trimesh(np.asarray(cc.vert_properties)[:, :3], np.asarray(cc.tri_verts), process=False)
fm2 = map_faces(sub, new, np.ones(len(sub.faces), bool))
shoot(sub, ub[fm2], PFX + "_buttress", 25)
shoot(arch, ua, PFX + "_arch", 20)
from PIL import Image
for nm in ("x", PFX + "_base", PFX + "_buttress", PFX + "_arch"):
    pass
