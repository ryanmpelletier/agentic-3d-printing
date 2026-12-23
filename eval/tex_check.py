import sys; sys.path.insert(0, "/app")
import bar
pieces, meta = bar.load_unit("armhvytrans")
print("texture:", meta["texture"])
try:
    bar._fetch(meta["texture"]); print("fetch ok")
except Exception as e:
    print("fetch failed:", e)
