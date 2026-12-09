# RAG UI

The React and TypeScript client has a landing page at `/`, Jarvis chat at
`/chat`, and a shared knowledge base at `/documents`. See the
[repository setup guide](../README.md) for PostgreSQL, Ollama, and FastAPI.

## Run and verify

Use a Node.js version supported by Vite (20.19+ in the 20.x line, or 22.12+).
Run these commands from `RAG-UI/`:

```bash
npm ci
cp .env.example .env
npm run dev
```

Use `Copy-Item .env.example .env` in Windows PowerShell. Open
<http://localhost:5173>. The default API is <http://localhost:8000>. The API's
`CORS_ORIGINS` must allow the browser origin when calling it directly.

```bash
npm run lint
npm run build
```

`npm run build` runs TypeScript checking and writes the production bundle
to `dist/`. `npm run preview` serves the built bundle for local inspection.

## API connection

| Setting | Default | Behavior |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Default backend URL for chat and documents. Set in [the UI environment file](.env.example) |
| `VITE_API_CHAT_ENDPOINT` | `/api/v1/chat` | Initializes the chat endpoint field in settings. Current requests use fixed `/api/v1` paths |

Chat connection settings are saved in the browser and can override the
configured base URL. The chat proxy option uses relative URLs via the
[Vite dev server proxy](vite.config.ts). The document client uses the configured
default API URL independently. With chat fallback enabled, an unreachable
backend can show a local status message. To check end-to-end connectivity,
verify database readiness, create a session, and stream an answer.

## Browser behavior

- **Chat** supports Markdown responses, a reasoning-level selector, and up to
  four attached images per turn. The browser reads image files as data URLs.
  The backend returns source metadata over SSE. The current UI consumes the
  streamed answer text and does not render that metadata.
- **Voice** uses browser speech recognition for dictation and speech synthesis
  for reading replies aloud when supported. Availability and speech processing
  depend on the browser.
- **History** and connection settings are mirrored in browser local storage.
  Removing a chat from the sidebar removes the local entry. The backend also
  persists sessions and exposes them through its API, with no delete-session
  route. Clearing local storage does not remove stored backend messages or images.
- **Documents** can be added by file upload or pasted text. The document list
  shows chunk counts and supports deletion from the shared backend corpus.

Start with [App.tsx](src/App.tsx) for routes, [hooks](src/hooks/) for state,
[API clients](src/services/) for transport and SSE parsing, and
[types](src/types/) for client-side contracts. See the
[backend guide](../RAG-Python/README.md#api) for the HTTP contract.
