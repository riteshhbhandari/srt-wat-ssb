# SSB Practice

## Run locally

Open two VS Code terminals.

```bash
# Terminal 1 — the Gemini key stays in backend/.env, never in the browser
npm run server

# Terminal 2 — React app
npm run dev
```

Run checks before committing:

```bash
npm test
npm run typecheck
npm run build
```

The Python backend in `backend/` uses only the standard library. It reads `GEMINI_API_KEY` from `backend/.env`, listens on the configured `HOST`/`PORT`, and Vite forwards `/api` requests to it during development. `npm run server` starts it with `python3`; the original Node implementation is kept at `server.mjs` for reference.

The Render deployment is defined in [`render.yaml`](./render.yaml). Render uses
`HOST=0.0.0.0`, its injected `PORT`, the start command
`python3 -m backend.server`, and `/api/health` as the HTTP health check.

## Deploy to production

The built frontend is a static SPA. The recommended setup is nginx as a reverse proxy that serves `dist/` and forwards `/api/*` to the Python backend:

```bash
# 1. Build the frontend
npm run build

# 2. Copy the frontend and backend files to your server
rsync -av dist/ /var/www/ssb-practice/dist/
rsync -av backend/ /var/www/ssb-practice/backend/ --exclude='.env'

# 3. Create the protected backend environment file
sudo install -d -m 700 /etc/ssb-practice
sudo install -m 600 /dev/null /etc/ssb-practice/backend.env
# Edit /etc/ssb-practice/backend.env and add GEMINI_API_KEY, GEMINI_MODEL, and PORT

# 4. Set the real domain in nginx.conf and install nginx
sudo cp nginx.conf /etc/nginx/sites-available/ssb-practice
sudo ln -s /etc/nginx/sites-available/ssb-practice /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

# 5. Run the Python backend as a managed service (restarts on crash)
sudo cp ssb-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable ssb-backend
sudo systemctl start ssb-backend

# 6. Add HTTPS (required for public production)
sudo certbot --nginx -d your-domain.com
```

See `nginx.conf` for the full reverse-proxy configuration and `ssb-backend.service` for the systemd unit file.

├── index.html                    # entry with SEO meta tags + <div id="root">
├── package.json                  # scripts: dev | server | build | preview
├── vite.config.ts                # React plugin + dev proxy: /api → http://127.0.0.1:8787
├── backend/                     # Python backend, independent from the frontend
│   ├── server.py                # Python stdlib HTTP -> Gemini proxy (8787)
│   ├── config.py                # environment loading and server settings
│   ├── gemini_client.py         # Gemini API transport
│   ├── analysis.py              # SRT analysis and fallback scoring
│   ├── pdf_generator.py         # PDF generation
│   ├── prompts.py               # centralized LLM prompt strings
│   ├── requirements.txt         # Python dependencies (currently standard library only)
│   └── .env                     # GEMINI_API_KEY (gitignored)
├── nginx.conf                   # production reverse-proxy config (static + /api proxy)
├── ssb-backend.service          # systemd unit file for running server.py on Linux
├── server.mjs                   # legacy Node backend, kept for reference
├── .gitignore                    # node_modules / dist / .env
├── tsconfig.json / tsconfig.node.json
├── dist/                         # production build (built OK)
├── src/
│   ├── main.tsx                  # ENTIRE app: 8 screens in one file (state machine)
│   ├── styles.css                # global styles (flexbox layout, typography, darkbtn, etc.)
│   ├── data/
│   │   ├── srtQuestions.ts       # SRTQuestion interface {id, situation}
│   │   └── words.ts              # 60 static words for the Word test
│   └── services/
│       ├── srtGenerator.ts       # POST /api/generate-srt → validates 60 Q's
│       ├── llm.ts                # client for POST /api/analyze-srt (Gemini AI analysis, heuristic fallback)
│       └── pdfGenerator.ts       # client for POST /api/word-pdf (PDF built server-side)
├── outputs/, work/               # empty scratch dirs
└── node_modules/
