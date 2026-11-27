# Img Gen

A minimal image generator with a key-free mock mode.

## Local setup

Use Python 3.11+ and Node 22.12+ (see `.nvmrc`).

```sh
make setup
make dev
```

Open [Img Gen](http://localhost:5173). The API health endpoint is `/api/health`. To change settings, copy `backend/.env.example` to `backend/.env`.

Run `make test` for the backend tests and frontend production build.
