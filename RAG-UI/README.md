# RAG UI

This React and TypeScript application is the browser client for the FastAPI RAG
service. For complete setup and startup instructions for Linux, macOS and
Windows, see the [repository setup guide](../README.md).

## UI-only development

Install Node.js 20.19+ or 22.12+, then from this directory run:

```bash
npm ci
cp .env.example .env
npm run dev
```

On Windows PowerShell, use `Copy-Item .env.example .env` instead of `cp`.
The dev server is at <http://localhost:5173>. The API must be running at
<http://localhost:8000>; its CORS allow-list must include
`http://localhost:5173` when the UI calls the API directly.

```bash
npm run build
npm run lint
```
