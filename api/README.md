# Flyon Yiwu Market — API (Fase 1, solo lectura)

API FastAPI de **solo lectura** sobre la misma base SQLite que usa la app Reflex.
No crea tablas, no migra y no escribe: cada conexión SQLite abre con
`PRAGMA query_only=ON` y `PRAGMA busy_timeout=5000`. No importa nada de `yiwu_app`.

## Correr

```bash
cd api
pip install -r requirements.txt
cp .env.example .env   # y ajustar valores
uvicorn app.main:app --host 127.0.0.1 --port 8002
```

Docs interactivas: http://127.0.0.1:8002/api/docs

## Configuración (env / `api/.env`)

| Variable | Default | Notas |
|---|---|---|
| `DATABASE_URL` | `sqlite:///../yiwu_dev.db` | Rutas relativas se resuelven desde `api/` |
| `SECRET_KEY` | igual que `yiwu_app/utils/auth.py` | **Debe ser la misma que Reflex** para compartir tokens |
| `IMAGE_SERVER_URL` | `https://images.flyon-yiwu-market.com` | |
| `REFS_DB_PATH` | `/var/flyon_refs/referencias.db` | BD externa de referencias (solo lectura) |
| `CORS_ORIGINS` | vacío (sin CORS) | Lista separada por comas |

## Endpoints

Todos bajo `/api`. Excepto `health` y `auth/login`, requieren token en
`Authorization: Bearer <token>` o en la cookie `yiwu_token` (la misma de Reflex).

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | `{"status":"ok"}` o 503 |
| POST | `/auth/login` | `{email, password}` → `{token, user}` |
| GET | `/auth/me` | Usuario actual |
| GET | `/lists?scope=mine\|all` | Listas con `product_count` |
| GET | `/lists/{id}` | Metadatos + `owner_name` + `is_own` |
| GET | `/lists/{id}/products?page=&page_size=&q=` | Paginado (máx 100), filtro por referencia/tienda |
| GET | `/products/{id}` | Producto completo |
| GET | `/refs/search?q=&store=` | Búsqueda en BD de referencias + `exported_at` |

Visibilidad: el admin ve todo; un no-admin ve sus listas y las de usuarios no-admin.
Lo que no puede ver responde 404.

## Tests

```bash
cd api
pip install -r requirements.txt -r requirements-dev.txt
python3 -m pytest -q
```
