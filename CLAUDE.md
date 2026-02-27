# Affinity - Project Notes for Claude

## Environment

- **Container runtime**: This project uses **Podman**, NOT Docker. Always use `podman` and `podman-compose` commands instead of `docker` and `docker-compose`.
- Backend: FastAPI (Python) with SQLAlchemy, Celery
- Frontend: Vite + TypeScript + React + Tailwind CSS
- Database: PostgreSQL 15
- Cache: Redis 7
- Auth: Google OAuth (+ Apple OAuth placeholder)

## Running the App

```bash
podman-compose -f docker-compose.yml -f docker-compose.dev.yml up
```

## Project Structure

- `backend/` - FastAPI app (`app/main.py` entrypoint)
- `frontend/` - Vite React app
- `docker-compose.yml` - Base compose config
- `docker-compose.dev.yml` - Dev overrides (hot reload, Vite dev server)
