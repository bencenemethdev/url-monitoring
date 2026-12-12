# Üzemeltetés, megfigyelhetőség és helyreállítás

## Metrikák, naplók és SLI/SLO

- API: `/metrics` Prometheus-formátumban; HTTP-kérésszám method/route/status dimenziókkal.
- Worker: `worker:8001/metrics`; próbák eredményszáma és latencia hisztogram.
- Tartós SLI: `uptime_availability_ratio` monitoronként, az adatbázis utolsó 7 napnyi méréseiből.
- Dashboard: Grafana automatikusan provisionálja az `ops/grafana/dashboards/uptime-watch.json` fájlt.
- Naplózás: JSON formátumú stdout logok időbélyeggel, szinttel, eseménnyel és monitor azonosítóval; titkok és teljes API-kulcs nem naplózódik.
- SLO: cél a sikeres ellenőrzések legalább 99%-a egy 7 napos megfigyelési ablakban. Az API egyedi, 1–720 órás ablakot fogad; a dashboard 7 napot mutat.

A mérési SLI próbaalapú és nem felhasználói kérésalapú rendelkezésre állás. A monitor gyakorisága, hálózat és az ingyenes felhő hidegindítása befolyásolja. Kevés mintánál az SLO torz lehet; az API közli a mintaszámot.

## Készenlét és hibaészlelés

- `GET /health`: folyamat él.
- `GET /ready`: adatbázis-elérés is rendben.
- A Compose worker adatbázis vagy ellenőrzési hibája JSON naplóban látszik; SQLAlchemy adatbázishiba után a worker a következő ciklusban újrapróbálkozik.
- Monitor-hálózati hiba sikertelen, időbélyeges Check rekord; nem némán eldobott kivétel.
- Cloud Actions workflow logolja a scheduled trigger hibáját és nem jelöl sikert, ha a check endpoint nem érhető el.

## Lokális mentés és helyreállítási próba

README [Mentés és visszaállítás](../README.md#mentés-és-visszaállítás) részében és az `ops/backup.ps1`, `ops/restore.ps1` scriptekben találhatók a `pg_dump` és `pg_restore` parancsok. A próba lépései:

1. Hozz létre tesztmonitort és ellenőrzési rekordot.
2. Készíts egy custom-format dumpot a `backups` mappába.
3. Állítsd le az API-t/workert, majd töltsd vissza a dumpot.
4. Indítsd újra a szolgáltatásokat, és ellenőrizd a monitor- és mérésrekordot API-n keresztül.
5. Rögzítsd a próbához használt parancsokat, eredményt és esetleges hibát a beadás saját bizonyítékában.

A backup útvonal a Compose `db-tools` service-re készült. A `backups` tartalma maradjon a repository-n kívül/verziókezelésen kívül. Felhőben Neon Free adatbázishoz külön `pg_dump` export kell; az ingyenes adatbázis nem helyettesíti a mentést.

**Visszaállítási próba:** a helyi PostgreSQL Compose környezetben létrehoztam egy `restore-probe` rekordot, custom-format `pg_dump` készült, a rekordot töröltem, majd a dump `pg_restore`-ral visszaállt. Az API újraindítása után a `GET /monitors` ismét visszaadta a rekordot. Az ideiglenes dumpot és a tesztkonténereket a próba után eltávolítottam.

## Visszaállítás és release

- Render Free szolgáltatás utolsó deployjainak egyikére a Render dashboard **Rollback** művelete állít vissza; ellenőrizd utána `/ready`, `/health` és egy SLO endpoint válaszát.
- További visszaállítás Gitből: reverteld a hibás commitot, várd meg a sikeres CI-t, és engedd a Git-linked új deployját. A változás így auditálható marad.
- Minden séma-változás Alembic migrációban történik. Destruktív migráció előtt külön adatbázismentés szükséges; downgrade csak akkor használható, ha a migráció downgrade művelete nem veszít szükséges adatot.
- A free Render rollback history limitált, Neon Free pedig nem ad fizetős szintű PITR-t; az ezeket meghaladó helyreállítás saját dumpból történik.

## Környezetek és titkok

- `development`: Docker Compose; helyi PostgreSQL és Prometheus/Grafana.
- `test`: SQLite memóriában, HTTP mockokkal; külső hálózati hozzáférés nélkül.
- `production` (bemutató cloud): Render web service + Neon PostgreSQL. `APP_ENV=production` mellett SQLite használata hibát ad.
- `.env.example` nem tartalmaz valódi titkot. Felhőben a DB URL és az API-kulcs Render env var, a GitHub scheduled job API-kulcsa GitHub secret. Ne használd ugyanazt a kulcsot más rendszerekben.

Cloud provider official plan references (a feltételek változhatnak):

- [Render free services and limitations](https://render.com/docs/free)
- [Neon pricing and Free plan limits](https://neon.com/pricing)
