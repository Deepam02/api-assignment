# Notes API

**Frontend (demo):** [https://api-assignment-pi.vercel.app/](https://api-assignment-pi.vercel.app/) — a basic static UI built only to satisfy the assignment’s frontend requirements, not a full product experience.

Multi-user REST backend for personal notes with JWT auth, sharing, optional search, and **note version history** (snapshots before each update; list and restore for owners).

## Stack

- **FastAPI** (async) · **Pydantic v2** · **python-jose** (HS256 JWT) · **passlib** + **bcrypt**
- **PostgreSQL** via **SQLAlchemy 2.x async** + **asyncpg**
- **Alembic** migrations · **Docker** + **docker-compose** (app only; DB is external)

## Environment

Copy [`.env.example`](.env.example) to `.env` and set:

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Async URL: `postgresql+asyncpg://user:pass@host:port/dbname` |
| `JWT_SECRET` | Secret for signing JWTs |
| `JWT_ALGORITHM` | Optional, default `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Optional, default `30` |

Do not commit `.env` (it is gitignored).

## Run locally with Docker

From the project root (with `.env` filled in):

```bash
docker compose build
docker compose run --rm api alembic upgrade head
docker compose up
```

API base URL: **http://localhost:8080** (see `docker-compose.yml` for port mapping).

## Non-Docker (optional)

```bash
python -m venv .venv
# activate: .venv\Scripts\activate (Windows) or source .venv/bin/activate (Unix)
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/register` | No | Register user |
| `POST` | `/login` | No | JWT `access_token` |
| `GET` | `/notes` | Bearer | List notes owned by user (`skip` / `limit` optional) |
| `POST` | `/notes` | Bearer | Create note |
| `GET` | `/notes/{id}` | Bearer | Get note (owner or shared) |
| `PUT` | `/notes/{id}` | Bearer | Update note (owner); saves prior version |
| `DELETE` | `/notes/{id}` | Bearer | Delete note (owner) |
| `POST` | `/notes/{id}/share` | Bearer | Share with user by email (owner) |
| `GET` | `/notes/{id}/history` | Bearer | Version list (owner) |
| `POST` | `/notes/{id}/restore/{version_num}` | Bearer | Restore version (owner) |
| `GET` | `/search` | Bearer | Search owner notes (`q`, optional `skip` / `limit`) |
| `GET` | `/about` | No | Assignment metadata |
| `GET` | `/openapi.json` | No | OpenAPI schema |

Protected routes expect header: `Authorization: Bearer <token>`.

## Tests

Manual integration script (requires a running server):

```bash
python test_notes_api.py http://127.0.0.1:8080
```
