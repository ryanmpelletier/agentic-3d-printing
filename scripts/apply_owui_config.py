"""Push system_prompt.md + MCP tool servers (eval/servers.json) into the live Open WebUI.

Open WebUI only reads its env config on first boot, so later changes go into its DB.
Run via: scripts/apply-owui-config.sh   (pipes this file into the open-webui container)
"""
import json, os, sqlite3, sys, time

payload = json.loads(sys.stdin.read())
db = sqlite3.connect("/app/backend/data/webui.db")


def get(key, default):
    row = db.execute("select value from config where key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def put(key, value):
    v = json.dumps(value)
    if db.execute("select 1 from config where key=?", (key,)).fetchone():
        db.execute("update config set value=?, updated_at=? where key=?", (v, int(time.time()), key))
    else:
        db.execute("insert into config(key, value, updated_at) values(?,?,?)", (key, v, int(time.time())))


servers = payload["servers"]
conns = [
    {
        "type": "mcp", "url": cfg["url"], "path": "", "auth_type": "none", "key": "",
        "config": {"enable": True, "function_name_filter_list": ",".join(cfg["allow"])},
        "info": {"id": sid, "name": cfg.get("name", sid.title()), "description": cfg.get("description", "")},
    }
    for sid, cfg in servers.items()
]
put("tool_server.connections", conns)

meta = get("models.default_metadata", {}) or {}
meta["toolIds"] = [f"server:mcp:{sid}" for sid in servers]
put("models.default_metadata", meta)

params = get("models.default_params", {}) or {}
params["system"] = payload["system"]
params.setdefault("temperature", 0.6)
put("models.default_params", params)

# Per-model overrides (Workspace > Models) would shadow the defaults; report them.
try:
    rows = db.execute("select id, params from model").fetchall()
    shadow = [r[0] for r in rows if r[1] and json.loads(r[1]).get("system")]
except sqlite3.Error:
    shadow = []
db.commit()
print("tool servers:", [c["info"]["id"] for c in conns])
print("default toolIds:", meta["toolIds"])
print("system prompt chars:", len(payload["system"]))
if shadow:
    print("NOTE: these models have their own system prompt overriding the default:", shadow)
