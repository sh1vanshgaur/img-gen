# Pixel Bake-Off

A cozy AI arena for image generation and captioning.

## Local setup

Use Python 3.11+ and Node 22.12+ (the repo includes an `.nvmrc`).

```sh
make setup
make dev
```

Open [the arena](http://localhost:5173). The API is at http://localhost:8000 and its health endpoint is `/api/health`. Copy `.env.example` to `.env` to override settings.

Run `make test` for the backend tests and frontend build.
