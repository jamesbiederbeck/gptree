#!/usr/bin/env python3
"""GPTree — local inference proxy. The frontend is index.html (also works standalone)."""

import math
import os
import re
import uuid
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

app = FastAPI(title="GPTree")

# ── in-process tree state (single-user local tool) ───────────────────────────
_nodes: dict[str, dict] = {}
_root: Optional[str] = None

BACKEND = os.environ.get("BACKEND", "textgen")

# textgen-webui / llama.cpp (any OpenAI-compatible /v1/completions server)
TEXTGEN_URL = os.environ.get("TEXTGEN_URL", "http://localhost:5000")

# portkey (server-side, if you'd rather not expose keys in the browser)
PORTKEY_API_KEY     = os.environ.get("PORTKEY_API_KEY", "")
PORTKEY_VIRTUAL_KEY = os.environ.get("PORTKEY_VIRTUAL_KEY", "")
PORTKEY_MODEL       = os.environ.get("PORTKEY_MODEL", "gpt-4o-mini")


def _make_node(token: str, parent_id: Optional[str] = None, prob: Optional[float] = None) -> dict:
    nid = "n" + uuid.uuid4().hex[:8]
    return {"id": nid, "token": token, "parent_id": parent_id, "children": [], "prob": prob}


def _path(node_id: str) -> str:
    """Reconstruct the full prompt by walking parent links from root to node."""
    parts, cur = [], node_id
    while cur:
        parts.append(_nodes[cur]["token"])
        cur = _nodes[cur]["parent_id"]
    return "".join(reversed(parts))


def _cy_node(n: dict) -> dict:
    label = n["token"].strip() or "·"
    if n.get("prob") is not None:
        label = f'{label}\n{n["prob"]:.0%}'
    return {"data": {"id": n["id"], "label": label, "token": n["token"], "pid": n["parent_id"]}}


def _cy_edge(parent_id: str, child_id: str) -> dict:
    return {"data": {"id": f"e-{parent_id}-{child_id}", "source": parent_id, "target": child_id}}


async def _top_tokens(prompt: str, n: int = 5) -> list[tuple[str, float]]:
    if BACKEND == "portkey":
        return await _top_tokens_portkey(prompt, n)
    return await _top_tokens_textgen(prompt, n)


async def _top_tokens_textgen(prompt: str, n: int) -> list[tuple[str, float]]:
    # /v1/completions — top_logprobs[0] is a {token: logprob} dict
    # Compatible with textgen-webui, llama.cpp server, and older OpenAI endpoints.
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"{TEXTGEN_URL}/v1/completions",
            json={"prompt": prompt, "max_tokens": 1, "logprobs": n},
        )
        r.raise_for_status()
        raw: dict[str, float] = r.json()["choices"][0]["logprobs"]["top_logprobs"][0]
    return sorted(((tok, math.exp(lp)) for tok, lp in raw.items()),
                  key=lambda x: x[1], reverse=True)[:n]


async def _top_tokens_portkey(prompt: str, n: int) -> list[tuple[str, float]]:
    # /v1/chat/completions — logprobs.content[0].top_logprobs is [{token, logprob}, ...]
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            "https://api.portkey.ai/v1/chat/completions",
            headers={
                "x-portkey-api-key":     PORTKEY_API_KEY,
                "x-portkey-virtual-key": PORTKEY_VIRTUAL_KEY,
            },
            json={
                "model": PORTKEY_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1, "logprobs": True, "top_logprobs": n,
            },
        )
        r.raise_for_status()
        entries: list[dict] = r.json()["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    return sorted(((e["token"], math.exp(e["logprob"])) for e in entries),
                  key=lambda x: x[1], reverse=True)[:n]


# ── routes ────────────────────────────────────────────────────────────────────

class SeedBody(BaseModel):
    prompt: str


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "index.html").read_text()


@app.post("/seed")
def seed(body: SeedBody):
    global _root
    _nodes.clear()
    _root = None
    tokens = re.findall(r"\S+\s*", body.prompt)
    if not tokens:
        raise HTTPException(400, "empty prompt")
    prev = None
    for tok in tokens:
        n = _make_node(tok, prev)
        _nodes[n["id"]] = n
        if prev:
            _nodes[prev]["children"].append(n["id"])
        else:
            _root = n["id"]
        prev = n["id"]
    elements = [_cy_node(n) for n in _nodes.values()]
    elements += [_cy_edge(n["parent_id"], n["id"]) for n in _nodes.values() if n["parent_id"]]
    return JSONResponse({"elements": elements})


@app.post("/tap/{node_id}")
async def tap(node_id: str):
    if node_id not in _nodes:
        raise HTTPException(404, "node not found")
    prompt = _path(node_id)
    top = await _top_tokens(prompt, n=5)
    existing = {_nodes[c]["token"] for c in _nodes[node_id]["children"]}
    added = []
    for token, prob in top:
        if token in existing:
            continue
        n = _make_node(token, node_id, prob=prob)
        _nodes[n["id"]] = n
        _nodes[node_id]["children"].append(n["id"])
        added.append({"node": _cy_node(n), "edge": _cy_edge(node_id, n["id"])})
    return JSONResponse({"added": added})


@app.post("/reset")
def reset_tree():
    global _root
    _nodes.clear()
    _root = None
    return JSONResponse({"status": "ok"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
