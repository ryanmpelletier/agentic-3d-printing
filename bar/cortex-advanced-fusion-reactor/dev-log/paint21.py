# v21 colouring (v19 + grey-triangle guard on buttress sides + thicker red rim)
# v19 colouring (U1: 1 red, 2 gunmetal, 3 light grey, 4 black)
#  base: engraved buttress detail (detail_cut.py) black; bowl black except red rim; platform black, letters light grey
#  arch: cables light grey; blocks, panels, crown body gunmetal; panel slots black; crown top red frame + black floor
exec(open("/exports/designs/.dev/detail_cut21.py").read())
comp = np.load("/exports/designs/.dev/game_comp.npy")
BOWL = 10; HEX = 11; CABLES = set(range(48, 57)); CROWN_TOP = 31
BLOCKS = {17, 19, 21, 24, 26, 28, 32, 40, 42, 18, 20, 22, 25, 27, 29, 33, 41, 43, 30}
gcb = comp[TID[dI]]
lb2 = lb.copy()
lb2[(gcb == BOWL) & (db < 2.5) & (lb != RED)] = BLK
hexp = (gcb == HEX) & (db < 2.5); print('hex pedestal faces', hexp.sum(), 'z', np.round(np.percentile(fcb[hexp, 2], [0, 100]), 1)); lb2[hexp] = BLK
plat = fcb[:, 2] < PLAT + 0.05
zl0, zl1 = np.percentile(fcb[letter, 2], [0.5, 99.5])                                       # text band (keeps the jack hole out)
letter2 = band & (dd > 0.25) & (dd < 1.1) & (fcb[:, 2] > zl0 - 0.3) & (fcb[:, 2] < zl1 + 0.3)   # any wall angle (Y diagonals)
jx = np.radians(329); jack = (np.abs(((np.degrees(np.arctan2(fcb[:, 1], fcb[:, 0])) - 329 + 180) % 360) - 180) < 8)   # face 7 (plug hole, no text)
print('letters near the jack face', (letter2 & jack).sum()); letter2 &= ~jack
print('letter faces', letter.sum(), '->', letter2.sum(), 'z', np.round(np.percentile(fcb[letter2, 2], [0, 100]), 2))
lb2[plat] = BLK; lb2[letter2] = SIL
# v21: grey sliver at the top of a buttress side (game texture gunmetal there) -> red, like the other sides
for g in SIDE_FACETS:
    n = fn[g]; f = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5) & (nb @ n > 0.95))
    p0 = fc[g] + n * (float(np.median((fcb[f] - fc[g]) @ n)) if len(f) else 0.0)
    on = (np.abs((fcb - p0) @ n) < 0.15) & (nb @ n > 0.98) & (np.linalg.norm(fcb - fc[g], axis=1) < 25)
    sl = on & (lb2 == GUN); print("side", g, "plane faces", on.sum(), "red", (on & (lb2 == RED)).sum(), "grey -> red", sl.sum(), "area", round(float(base.area_faces[sl].sum()), 1))
    lb2[sl] = RED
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
np.savez("/exports/designs/.dev/v21_prerim.npz", V=new.vertices, F=new.faces, labs=labs, fcb=fcb, lb2=lb2)
if os.environ.get("STOP"): raise SystemExit
# v21: thicker red rim: cut the whole base at RIM_H below the rim top, then paint the bowl walls above the cut red
RIM_H = float(os.environ.get("RIM_H", 0.8))
cN = new.triangles_center; nN = new.face_normals; rN = np.linalg.norm(cN[:, :2], axis=1)
rt = (labs == RED) & (nN[:, 2] > 0.9) & (cN[:, 2] > 60) & (rN > 30.8)
ztop = float(np.median(cN[rt, 2])); r0, r1 = np.percentile(rN[rt], [0.5, 99.5]); z0 = ztop - RIM_H + 0.0137
print("rim top", round(ztop, 3), "r", round(float(r0), 1), round(float(r1), 1), "cut z", round(z0, 3))
exec(open("/exports/designs/.dev/zsplit.py").read().split("if __name__")[0])
cutm, pm = zsplit(new, z0)
print("rim cut faces", len(new.faces), "->", len(cutm.faces), "watertight", cutm.is_watertight)
labs = labs[pm]; new = cutm; tri_src = tri_src[pm]
cN = new.triangles_center; nN = new.face_normals; rN = np.linalg.norm(cN[:, :2], axis=1)
wall = (labs == BLK) & (np.abs(nN[:, 2]) < 0.9) & (cN[:, 2] > z0) & (cN[:, 2] < ztop + 0.05) & (rN > r0 - 3) & (rN < r1 + 3)
print("rim wall faces -> red", wall.sum(), "area", round(float(new.area_faces[wall].sum()), 1)); labs[wall] = RED
# v21: grey triangle on the upper outer side of one buttress (plane x=-11.11 at the +y buttress); the other 5 copies are all red.
# Check all 6 copies (3 buttresses x 2 mirrored sides) and turn any grey on them red.
P0 = np.array([-11.11, 35.6, 47.2]); N0 = np.array([-1., 0, 0])
for k in range(3):
    th = np.radians(120 * k); Rz = np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])
    for mir in (1, -1):
        p = Rz @ (P0 * [mir, 1, 1]); nn = Rz @ (N0 * [mir, 1, 1])
        on = (np.abs((cN - p) @ nn) < 0.1) & (nN @ nn > 0.98) & (np.linalg.norm(cN - p, axis=1) < 12)
        tg = on & (labs == GUN); print("buttress plane", k, mir, "faces", on.sum(), "grey -> red", tg.sum(), "area", round(float(new.area_faces[tg].sum()), 2))
        labs[tg] = RED
new.export(f"{OUT}/cortex_afus_v21_base.stl")
# ---- arch (assembled frame, +10 raise undone for the texture lookup)
arch = trimesh.load("/exports/designs/.dev/arch_slots_assembled.stl")
fca = arch.triangles_center; na = arch.face_normals
z = fca[:, 2].copy(); zu = np.where(z > 111.5, z - 10, np.where(z > 106.5, 101.5, np.where(z > 87, z - 5, np.where(z > 82, 82, z))))
da, ia = tree.query(np.c_[fca[:, :2], zu]); gca = comp[TID[ia]]
la = np.full(len(fca), SIL)
la[np.isin(gca, list(BLOCKS))] = GUN
top = gca == CROWN_TOP; tl = FACE_LAB[fid[TID[ia]]]
la[top] = np.where(tl[top] == RED, RED, np.where(tl[top] == BLK, BLK, GUN))
la = bar._smooth_labels(arch, la, 2)
panels = json.load(open("/exports/designs/.dev/arch_panels_v016.json"))
slot = np.zeros(len(fca), bool)
for p_ in panels:
    c_, u, v, n = (np.array(p_[k]) for k in "cuvn")
    rel = fca - c_; sl = min(5.6, p_["h"] - 2.4); ru = rel @ u
    inb = (rel @ n < -0.05) & (rel @ n > -0.85) & (np.abs(rel @ v) < sl / 2 + 0.05)
    slot |= inb & (np.min(np.abs(ru[:, None] - np.array([-3.5, 0, 3.5])), axis=1) < 1.05)
la[slot] = BLK
rr = np.linalg.norm(fca[:, :2], axis=1); crown = zu > 140
rmin_red = rr[crown & (la == RED) & (na[:, 2] > 0.9)].min() if (crown & (la == RED) & (na[:, 2] > 0.9)).any() else 0
floor = crown & (na[:, 2] > 0.9) & (la != RED) & (rr < rmin_red + 0.05)
print("crown floor faces", floor.sum(), "r <", round(float(rmin_red), 2), "z", np.round(np.percentile(fca[floor, 2], [0, 100]), 2) if floor.any() else None)
la[floor] = BLK
perm = np.array([3, 1, 2, 0]); PAL_U1 = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
ub, ua = perm[labs], perm[la]
for nm, lab in (("base", ub), ("arch", ua)):
    print(nm, {["red", "gun", "lgrey", "black"][i]: round(float((lab == i).mean()), 3) for i in range(4)})
np.save(f"{OUT}/.labels_base_u1.npy", ub); np.save(f"{OUT}/.labels_arch_u1.npy", ua)
bar.write_painted_3mf(new, ub, PAL_U1, f"{OUT}/cortex_afus_v21_base_color_u1.3mf", "cortex_afus_v21_base")
ap = arch.copy(); ap.apply_transform(R(np.pi, [1, 0, 0])); ap.apply_translation([0, 0, -ap.bounds[0][2]])
pass  # arch unchanged: use v20
# ---- renders
D = "designs/cortex_afus/v021_test"
def shoot(mesh, lab, name, deg, pal=PAL_U1):
    m = mesh.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(m, lab, pal, f"{OUT}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
globe = trimesh.creation.icosphere(subdivisions=4, radius=38.1); globe.apply_translation([0, 0, 103.94])
shoot(trimesh.util.concatenate([new, arch, globe]), np.r_[ub, ua, np.full(len(globe.faces), 4)], "v21_assembled", 20, PAL_U1 + ["#ff6040"])
shoot(new, ub, "v21_base", 20)
shoot(new, ub, "v21_xside", -60)
shoot(new, ub, "v21_side", -30)
shoot(new, ub, "v21_side2", 150)
# close-up: buttress at +y, cut out as a closed solid
box = mf.Manifold.cube((52, 40, 70)).translate((-26, 36, 0))
cm = mf.Manifold(mf.Mesh(vert_properties=np.asarray(new.vertices, np.float32), tri_verts=np.asarray(new.faces, np.uint32))).as_original()
cid = cm.original_id(); cc = (cm ^ box).to_mesh()
cf = np.asarray(cc.face_id); ri = np.asarray(cc.run_original_id); rx = np.asarray(cc.run_index); own = np.zeros(len(cf), bool)
for r in range(len(ri)):
    if ri[r] == cid: own[rx[r] // 3:rx[r + 1] // 3] = True
sub = trimesh.Trimesh(np.asarray(cc.vert_properties)[:, :3], np.asarray(cc.tri_verts), process=False)
fm2 = map_faces(sub, new, np.ones(len(sub.faces), bool))
shoot(sub, ub[fm2], "v21_buttress", 25)
shoot(arch, ua, "v21_arch", 20)
from PIL import Image
for nm in ("v21_assembled", "v21_base", "v21_buttress", "v21_arch"):
    pass
