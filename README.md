# Webprobe ai

A full-stack security and functional testing platform that scans any website URL, uploaded source file/folder/ZIP archive, or isolated practice lab.

## Project Structure

```
project/
├── backend/           # FastAPI Python backend
│   ├── app/
│   │   ├── api/       # Routers: attack, auth, dashboard, lab, payload, report
│   │   ├── models/    # SQLAlchemy models
│   │   ├── schemas/   # Pydantic schemas
│   │   ├── core/      # Security, rate limiting
│   │   ├── scripts/   # DB seeding utilities
│   │   └── services/  # Attack engine, lab manager, AI service, report generator
│   └── templates/     # Jinja2 report templates
├── frontend/          # React/Vite/TypeScript frontend
└── labs/              # Vulnerable labs
```

## Getting Started

### Backend

1. Install Python 3.10+
2. Set environment variables:
   ```bash
   export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
   export DATABASE_URL=sqlite:///./database.db  # or a PostgreSQL URL
   ```
3. Run the backend:
   ```bash
   cd backend/app && pip install -r ../requirements.txt && uvicorn app.main:app --port 8000
   ```

### Frontend

```bash
cd frontend && npm install && npm run dev
```

## Security Note

This platform is designed for educational purposes. All attacks execute against isolated, intentionally vulnerable environments.