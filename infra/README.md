# infra/ — local infrastructure

> Status: planned (Phase 1). Not yet implemented.
> Docker is **not installed** on the development PC as of 2026-12-24; the default development
> database is therefore SQLite and the MySQL setup is untested.

## docker-compose.yml

One service: MySQL 8, port 3306, data in a named volume, credentials from the root `.env`
(`MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`).

```powershell
# requires Docker Desktop
docker compose --env-file .env -f infra\docker-compose.yml up -d
# then in .env: DB_ENGINE=mysql
python backend\manage.py migrate
```

## Huawei Cloud (Phase 3)

Deployment notes (ECS, RDS for MySQL, IoTDA, ModelArts, SMN, OBS) will be added here.
