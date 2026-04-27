# GPTree

Interactively explore an LLM's token probability tree. Seed a prompt, tap any node to expand the top 5 most probable next tokens, and branch in as many directions as you like.

## GitHub Pages (Portkey)

`index.html` is a self-contained static page. Deploy it to GitHub Pages and open it in a browser. On first visit it will prompt for Portkey credentials, which are saved to `localStorage`.

No build step. No server.

## Local (Python + local inference)

Runs a FastAPI server that proxies to a local inference backend and serves `index.html`. The page auto-detects `localhost` and routes API calls through the Python server instead of calling Portkey directly.

```bash
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

Then open [http://localhost:8000](http://localhost:8000).

### Backends

Select with the `BACKEND` env var (default: `textgen`).

**textgen-webui** — requires the `--api` flag:
```bash
BACKEND=textgen TEXTGEN_URL=http://localhost:5000 uvicorn app:app --reload --port 8000
```

**llama.cpp** — `llama-server` exposes the same `/v1/completions` API:
```bash
BACKEND=textgen TEXTGEN_URL=http://localhost:8080 uvicorn app:app --reload --port 8000
```

**Portkey (server-side)** — keeps credentials off the browser entirely:
```bash
BACKEND=portkey \
PORTKEY_API_KEY=pk-... \
PORTKEY_VIRTUAL_KEY=openai-... \
PORTKEY_MODEL=gpt-4o-mini \
uvicorn app:app --reload --port 8000
```

## Usage

1. Type a seed prompt (e.g. `I will`) and click **Seed** or press Enter
2. Tap any node — the top 5 most probable next tokens appear as children with percentages
3. Tap an already-expanded node to go deeper from a child
4. Hover a node to preview the full prompt path sent to the model
5. Drag a node to reposition it along with all its descendants
6. Click ⚙ to switch backends or update credentials
