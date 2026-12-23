import sys; sys.path.insert(0,"/app")
import bar, numpy as np
for u in sys.argv[1:]:
    pieces, meta = bar.load_unit(u); pieces = bar.finalize(pieces); pieces,_ = bar.visible_pieces(pieces, set())
    _, c = bar.color_samples(pieces, meta["texture"], bar.TEAM_COLORS[u[:3]], 0.6)
    X, Y = bar.tone_curve(u, c)
    print(u, "q", bar._ref_render_lum(u), "curve", [round(x) for x in X], [round(y) for y in Y])
