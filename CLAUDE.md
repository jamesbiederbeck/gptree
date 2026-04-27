# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

GPTree is a single-page local web tool for manually exploring an LLM's token probability tree. The user seeds a prompt, then taps nodes in a Cytoscape.js DAG to sample the next token from a running textgen-webui instance. Each tap builds a new branch so different continuations can be explored side-by-side.

## Running

```bash
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

Set `TEXTGEN_URL` if textgen-webui is not on `http://localhost:5000`:
```bash
TEXTGEN_URL=http://192.168.1.5:5000 uvicorn app:app --reload
```

## Architecture

Everything lives in `app.py` — FastAPI backend + HTML/JS frontend embedded as a string constant `_HTML`.

**Backend state**: `_nodes` (dict of node dicts) and `_root` are module-level globals. Single-user local tool; no persistence.

**Key flow**:
1. `POST /seed` — tokenises the seed string with `re.findall(r"\S+\s*", ...)` (keeps trailing space attached to each token so concatenation reconstructs the original faithfully), builds a linked list of nodes, returns Cytoscape element descriptors.
2. `POST /tap/{node_id}` — walks `parent_id` links to reconstruct the full prompt string, calls textgen-webui `/v1/completions` with `max_tokens=1`, appends the new token as a child node, returns the new node + edge descriptors.

**Frontend**: Cytoscape.js (loaded from unpkg CDN) renders the DAG with the `dagre` layout (`rankDir: LR`). A separate `nodeMap` object mirrors node data for prompt-path reconstruction without querying the graph. On tap, the new node and edge are added incrementally and the layout is re-run with a short animation.

## textgen-webui API

Uses the OpenAI-compatible endpoint (requires `--api` flag in textgen-webui):
```
POST /v1/completions
{"prompt": "...", "max_tokens": 1, "temperature": 1.0}
```
Response: `choices[0].text` is the sampled token (may include a leading space).
