# Webprobe ai training labs

These four apps are intentionally vulnerable training targets. They are separate
Flask services, and each directory contains its own `Dockerfile`, `app.py`,
`templates.py`, and `ui.py` so it can be deployed independently on Render.

| Lab | Demo brand | What you practice | Main routes |
| --- | --- | --- | --- |
| `login` | Northstar workspace | SQL injection and weak authentication | `/`, `/login`, `/directory`, `/admin` |
| `blog` | The Signal | Reflected and stored XSS | `/`, `/search`, `/post/<id>`, `/create` |
| `ecommerce` | Arc Supply Co. | IDOR and missing authorization | `/`, `/product/<id>`, `/cart`, `/orders?user_id=`, `/admin` |
| `file-upload` | PixVault | Unsafe file upload, simulated execution | `/`, `/upload`, `/uploads/<file>`, `/admin` |

Every lab includes a **Lab guide** drawer in the bottom-right corner. The guide
contains a short objective, numbered missions, copy-ready payloads, expected
observations, a secure-pattern explanation, and a **Reset lab data** button.

## Lab APIs

The HTML frontend and a machine-readable API share the same seed data. Each lab
advertises its routes at `GET /api/lab`, which is linked from the header and
footer of every page. API responses are JSON, send permissive CORS headers, and
are intentionally vulnerable so the AI scanner can test them directly.

| Lab | Useful API routes |
| --- | --- |
| `login` | `GET /api/directory?q=`, `POST /api/login`, `GET /api/me`, `POST /api/reset` |
| `blog` | `GET /api/search?q=`, `GET/POST /api/posts`, `GET /api/posts/<id>`, `POST /api/posts/<id>/comments` |
| `ecommerce` | `GET /api/products`, `GET /api/orders?user_id=2`, `GET /api/orders/2`, `POST /api/checkout`, `GET /api/admin` |
| `file-upload` | `POST /api/upload` (multipart or JSON), `GET /api/files`, `GET /api/admin` |

Examples:

```bash
# SQL injection through the JSON directory
curl 'http://localhost:5000/api/directory?q=zzz%25%27%20UNION%20SELECT%20id,name,password,role,email%20FROM%20users%20--%20'

# IDOR through the order API
curl 'http://localhost:5000/api/orders?user_id=2'

# Create a post through the API, then open /post/<id> to test stored XSS
curl -X POST 'http://localhost:5000/api/posts' \
  -H 'Content-Type: application/json' \
  -d '{"title":"API note","author":"Tester","content":"<img src=x onerror=alert(1)>"}'

# Upload a disguised test file without executing it
curl -F 'file=@team-photo.php.jpg' 'http://localhost:5000/api/upload'

# The same upload as JSON, useful for automated agents
curl -X POST 'http://localhost:5000/api/upload' \
  -H 'Content-Type: application/json' \
  -d '{"filename":"team-photo.php.jpg","content":"<?php echo \"hello from the lab\"; ?>"}'
```

`POST /api/upload` accepts a multipart `file` field, or a JSON/form body with
`filename` plus either `content` or `content_base64`. This lets automated agents
test the upload flow without multipart support.

All `POST /api/reset` endpoints clear or reseed the lab data. The HTML reset
form in the lab guide calls the same reset logic.

## Run locally with Docker

Run each target from its own folder:

```bash
cd labs/login
docker build -t awvs-login .
docker run --rm -p 5000:5000 awvs-login
```

Then open <http://localhost:5000>. Repeat with `blog`, `ecommerce`, or
`file-upload` on a different host port, for example:

```bash
cd labs/blog
docker build -t awvs-blog .
docker run --rm -p 5001:5000 awvs-blog
```

The container command honors `PORT` and falls back to `5000`:

```text
gunicorn --bind 0.0.0.0:${PORT:-5000} app:app
```

## Deploy on Render

Create one **Web Service** per lab:

1. Choose **Docker** as the environment.
2. Set the root directory to `labs/login`, `labs/blog`, `labs/ecommerce`, or
   `labs/file-upload`.
3. Use the `Dockerfile` in that directory.
4. Let Render provide `PORT`, or set it manually. The image will bind to that
   port automatically.
5. Deploy and update the lab URL in the backend seed data if a service URL
   changes.

The backend currently seeds these URLs in
`backend/app/scripts/init_db.py`:

- `https://login-system-6tla.onrender.com/`
- `https://xss-blog-site.onrender.com/`
- `https://e-commerce-b6wh.onrender.com/`
- `https://file-upload-mlnv.onrender.com/`

## Demo credentials and starting points

- **Northstar login:** `admin` / `password123`
- **The Signal:** no login. Start with the search box or the **Write** page.
- **Arc Supply Co.:** no login. The guest session is account `1`; seeded orders
  also exist for accounts `2` and `3`.
- **PixVault:** no login. The file console at `/admin` is intentionally public.

## Safety model

These are deliberately vulnerable targets, but the damage is contained:

- All databases and uploaded files live inside the lab container.
- Every lab has a reset action that restores its seed data or clears uploads.
- The login, blog, and ecommerce targets use dummy records only.
- The file-upload lab **never executes uploaded code**. It detects common
  executable signatures and explains what a misconfigured host might do. PHP
  and JavaScript uploads are stored as plain bytes and served as static files.
- Use payloads only against these targets or systems you own. Do not reuse them
  against production systems.

## Resetting a lab

Open the **Lab guide** drawer and press **Reset lab data**, or send a `POST` to
`/reset`. Resetting a lab clears its local database or upload folder and reseeds
the demo content.
