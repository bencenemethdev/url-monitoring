# Beadási bizonyítékok

Ez a dokumentum a projekt reprodukciójához és értékeléséhez szükséges bizonyítékok helye. A `[kitöltendő]` részeket a beadás előtt tényleges futási eredményekkel kell kiegészíteni; előre nem állítunk valódi cloud- vagy CI-eredményt.

## Automatizált ellenőrzések

- CI workflow: `[kitöltendő: GitHub Actions futás linkje]`
- Python 3.10 és 3.12 tesztek: `[kitöltendő: zöld futás]`
- Ruff lint: `[kitöltendő: zöld futás]`
- Dependency audit: `[kitöltendő: zöld futás]`
- Trivy source/image scan: `[kitöltendő: zöld futás]`
- SBOM artifact: `[kitöltendő: artifact linkje vagy neve]`
- Compose smoke test: a CI `compose-smoke` jobja ellenőrzi az API readiness-t, Prometheus readiness-t és Grafana health választ.
- Neon policy build: `npm run build` sikeres; a production branch állapota egyezik a `neon.ts` policyval.
- Neon E2E: Dockerből futó API migrált, monitort hozott létre, 200-as checket rögzített és 100%-os SLO-t adott; a próbarekord törölve lett.

## Felhasználói folyamat és helyreállítás

Az automatizált fő folyamat:

```text
monitor létrehozása → ütemezett HTTP check → 503 hiba rögzítése
→ következő 200 válasz → history és SLO lekérdezése
```

Futtatás:

```powershell
pytest tests/test_api.py::test_monitor_flow_records_failure_recovery_and_slo
```

Eredmény: `[kitöltendő: pytest kimenet]`

## Backup és restore bizonyíték

Futtatási napló vagy képernyőkép helye: `[kitöltendő]`

Ellenőrzési sorrend:

1. `restore-probe` monitor létrehozása.
2. `./ops/backup.ps1` vagy `pg_dump --format=custom` mentés készítése.
3. A rekord törlése.
4. `pg_restore --clean --if-exists --no-owner` futtatása.
5. A rekord API-n keresztüli újbóli lekérdezése.

Elvárt eredmény: a törölt `restore-probe` rekord a restore után ismét lekérdezhető.

## Deploy, verziózás és rollback

- Release tag: `[kitöltendő: például v1.0.0]`
- CI-gated deploy: `[kitöltendő: Render deploy link vagy időpont]`
- Health/readiness ellenőrzés: `[kitöltendő]`
- Rollback vagy Git revert: `[kitöltendő: commit/tag és eredmény]`

## Megfigyelhetőség

- Grafana dashboard képernyőkép: `[kitöltendő]`
- Render deployment: `d88a487` commit, szolgáltatás live és `/health` 200 választ adott.
- Prometheus metrikák: `uptime_availability_ratio`, `uptime_checks_total`, `uptime_check_latency_seconds`
- Strukturált JSON log példa: `[kitöltendő]`
- SLO cél: legalább 99% sikeres ellenőrzés a dokumentált megfigyelési ablakban.

## Titokkezelés

- Valódi titok nincs a repositoryban.
- A helyi `.env` a `.gitignore` része.
- A cloud `DATABASE_URL` és `API_KEY` szolgáltatói secret/env beállításként szerepel.
- A scheduled workflow az API-kulcsot GitHub Secretből olvassa.

## Actual local recovery evidence

The recovery scripts were executed against a disposable local Docker Compose PostgreSQL database on 2026-12-12:

```text
created_id=1
Backup created successfully.
deleted_before_restore=true
Restore completed successfully.
restored_id=1
restore_verification=passed
```

The temporary containers, volumes, and dump were removed after verification. The Grafana screenshot still needs to be added before submission.

## CI run

Latest successful GitHub Actions run:

https://github.com/bencenemethdev/url-monitoring/actions/runs/49022395829

Successful `v1.0.0` release workflow, including image publication and release artifacts:

https://github.com/bencenemethdev/url-monitoring/actions/runs/49022720895

Successful scheduled cloud check workflow:

https://github.com/bencenemethdev/url-monitoring/actions/runs/49024865460

Grafana dashboard screenshot: [`grafana_screenshot.jpg`](evidence/grafana_screenshot.jpg). It shows the provisioned Uptime Watch dashboard with availability, checks per second, p95 latency, and API request rate data.

Render rollback screenshot: [`rollback_deploy_works_in_render.jpg`](evidence/rollback_deploy_works_in_render.jpg). It shows a successful Dashboard rollback and subsequent `/health` checks returning HTTP 200.
