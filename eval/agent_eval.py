"""Headless replica of the Open WebUI agent loop, for testing prompts end to end.

Same model, same system prompt (system_prompt.md), same MCP servers and tool
allowlists as the live chat. Saves every image the tools return plus a transcript.

usage (from repo root):  eval/run.sh "Design a wall hook for a 20 mm dowel"
"""
import asyncio, base64, contextlib, json, os, re, sys, time
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

LLM = os.environ.get("LLM_URL") or os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"   # from .env via eval/run.sh
MODEL = os.environ.get("LLM_MODEL") or "qwen3.8-27b"
SERVERS = json.loads(Path("/repo/eval/servers.json").read_text())
SYSTEM = Path("/repo/system_prompt.md").read_text()
MAX_STEPS = int(os.environ.get("MAX_STEPS", "45"))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower())[:40].strip("_")


async def main(prompt):
    run_dir = Path("/repo/eval/runs") / f"{time.strftime('%m%d_%H%M%S')}_{slug(prompt)}"
    run_dir.mkdir(parents=True)
    log = open(run_dir / "log.txt", "w")

    def out(msg):
        print(msg, flush=True)
        log.write(msg + "\n"); log.flush()

    async with contextlib.AsyncExitStack() as stack:
        sessions, tools, owner = {}, [], {}
        for name, cfg in SERVERS.items():
            r, w, *_ = await stack.enter_async_context(streamable_http_client(cfg["url"]))
            s = await stack.enter_async_context(ClientSession(r, w))
            await s.initialize()
            sessions[name] = s
            for t in (await s.list_tools()).tools:
                if t.name in cfg["allow"]:
                    schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None)
                    tools.append({"type": "function", "function": {"name": t.name, "description": t.description or "", "parameters": schema}})
                    owner[t.name] = name
        out(f"PROMPT: {prompt}\nTOOLS: {sorted(owner)}\n")
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        t0, img_n = time.time(), 0
        async with httpx.AsyncClient(timeout=900) as http:
            for step in range(MAX_STEPS):
                resp = (await http.post(LLM, json={"model": MODEL, "messages": msgs, "tools": tools, "temperature": 0.6, "max_tokens": 16000})).json()
                if "choices" not in resp:
                    out(f"LLM ERROR: {json.dumps(resp)[:500]}"); break
                m = resp["choices"][0]["message"]
                msgs.append({k: v for k, v in m.items() if k in ("role", "content", "tool_calls") and v})
                if not m.get("tool_calls"):
                    out(f"\n=== FINAL ({time.time()-t0:.0f}s, {step} LLM turns) ===\n{(m.get('content') or '').strip()}")
                    break
                images = []
                for tc in m["tool_calls"]:
                    name = tc["function"]["name"]
                    try:
                        args = json.loads(tc["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if name not in owner:
                        text = f"Error: unknown tool {name}"
                    else:
                        try:
                            res = await sessions[owner[name]].call_tool(name, args)
                            text = ""
                            for c in res.content:
                                if c.type == "text":
                                    text += c.text
                                elif c.type == "image":
                                    img_n += 1
                                    (run_dir / f"img_{img_n:02d}_{name}.png").write_bytes(base64.b64decode(c.data))
                                    mime = getattr(c, "mime_type", None) or getattr(c, "mimeType", None) or "image/png"
                                    images.append(f"data:{mime};base64,{c.data}")
                        except Exception as e:  # noqa: BLE001
                            text = f"Error: {type(e).__name__}: {e}"
                    args_s = json.dumps(args)
                    code = args.get("code")
                    if code:
                        args_s = f"code[{len(code.splitlines())} lines]: " + " | ".join(code.strip().splitlines()[:2])[:120]
                    flag = "ERR" if re.search(r"^(Error|Slicing FAILED|Not sliced)|Traceback|FAIL", text[:300]) else "ok "
                    out(f"[{time.time()-t0:5.0f}s] {flag} {owner.get(name,'?')}.{name}({args_s[:150]}) -> {text[:220]!r}")
                    msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": text or "(no text)"})
                if images:
                    msgs.append({"role": "user", "content": [{"type": "text", "text": "Here are the images from the tool results above. Please analyze them."}] + [{"type": "image_url", "image_url": {"url": u}} for u in images]})
            else:
                out("STOPPED: max steps reached")
        (run_dir / "transcript.json").write_text(json.dumps([m for m in msgs if m["role"] != "system"], indent=1)[:5_000_000])
        out(f"run dir: {run_dir}")


asyncio.run(main(" ".join(sys.argv[1:])))
