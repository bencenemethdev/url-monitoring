# Uptime Watch

Python-alapú URL-elérhetőség-figyelő szolgáltatás. A REST API monitorokat kezel, a worker ütemezetten HTTP-próbákat hajt végre, az eredmények PostgreSQL-ben maradnak, az API pedig mérési előzményt és elérhetőségi SLI-t ad. A projekt célja egy reprodukálható fejlesztési és üzemeltetési folyamat bemutatása; nem production SLA-val kínált monitorozó szolgáltatás.

## Követelmények

- Docker Desktop és Docker Compose v2
- API-kulcs és Grafana-jelszó lokális beállítása
- Teszteléshez Python 3.10 vagy újabb

## Helyi indítás

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Másold a generált véletlen értéket a `.env` `API_KEY` sorába. Cseréld a `POSTGRES_PASSWORD` és a külön lokális `GRAFANA_PASSWORD` helyőrző értékét is. A `.env` fájl nincs verziókezelve; valódi vagy felhőből származó jelszót ne tegyél a repositoryba. A `CHANGEME` helyőrzővel az API nem indul el.

```powershell
docker compose up --build -d
docker compose ps
curl.exe http://localhost:8000/health
curl.exe http://localhost:8000/ready
```

Az API-dokumentáció: <http://localhost:8000/docs>. A Prometheus és Grafana felülete csak a helyi gépen érhető el:

- Prometheus: <http://localhost:9090>
- Grafana: <http://localhost:3000> (`admin`, a `.env`-ben megadott jelszó)

A worker alapértelmezés szerint percenként fut. Új monitor alapértelmezett periódusa 5 perc; helyben 30–86400 másodperc közötti érték adható meg. A felhőben a minimum 1800 másodperc, mert ott az időzített workflow félóránként indul.

## API-példa (PowerShell)

Állítsd be ugyanazt a kulcsot, amit a `.env`-be írtál:

```powershell
$apiKey = "a .env API_KEY értéke"
$headers = @{ Authorization = "Bearer $apiKey" }
$body = @{
    name = "Example status"
    url = "https://example.com"
    interval_seconds = 300
} | ConvertTo-Json

$monitor = Invoke-RestMethod `
    -Method Post `
    -Uri http://localhost:8000/monitors `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body

Invoke-RestMethod -Uri "http://localhost:8000/monitors/$($monitor.id)/checks" -Headers $headers
Invoke-RestMethod -Uri "http://localhost:8000/monitors/$($monitor.id)/slo?window_hours=24" -Headers $headers
```

Minden monitor- és mérési adatot olvasó vagy módosító útvonal bearer API-kulcsot kér. A `/health`, `/ready` és helyi Prometheus-scrape-hez használt `/metrics` útvonal kivétel. Monitor URL-jében csak HTTP/HTTPS, nyilvános IP-re feloldódó cél, valamint credential nélküli URL használható; átirányítást a checker nem követ.

## Fejlesztés és ellenőrzés

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
ruff check app migrations tests
pytest
docker build -t uptime-watch:local .
```

Az integrációs tesztek SQLite-ot és HTTPX mock transportot használnak, így sem külső internetes célpontot, sem felhőfiókot nem igényelnek. A séma migrációit az Alembic kezeli; helyben az API konténer indulásakor fut le az `alembic upgrade head`.

A közvetlen és tranzitív Python-csomagok verziója a `requirements.txt` és `requirements-dev.lock` fájlokban rögzített. A Docker Compose adatbázis/monitorozó képei, valamint a Python konténer alapképe digest alapján vannak pinelve; verziófrissítéskor az új képeket CI-vel újra kell ellenőrizni.

A CI runtime dependency-auditja külön Python 3.12 jobban fut; a lokális, Python 3.10-et is támogató teszt lock nem tartalmazza az audit eszköz saját tranzitív csomagjait.

## Felhőbe telepítési út (ingyenes csomag)

A helyi Compose az elsődleges, reprodukálható fejlesztői és tesztkörnyezet. A `render.yaml` egy ingyenes Render web service-t deklarál, amelyet a repository GitHubhoz csatlakoztatása után lehet Blueprintként létrehozni. Válaszd az **After CI Checks Pass** automatikus telepítési módot. A `render.yaml`-ban rögzített `checksPass` mód miatt egy sikertelen CI futás nem adhat ki új verziót.

1. Tedd a `kotprog` mappát GitHub repositoryba, és csatlakoztasd a Renderhez.
2. Készíts ingyenes Neon Postgres adatbázist, majd a Render szolgáltatás `DATABASE_URL` változójába másold a Neon TLS-kapcsolati URL-jét. Használj titkos, külön API-kulcsot is a `API_KEY` változóhoz.
3. A repository **Settings → Secrets and variables → Actions** részében állítsd be:
   - `MONITORING_API_URL` (variable): például `https://<render-service>.onrender.com`
   - `MONITORING_API_KEY` (secret): ugyanaz az API-kulcs, mint a Render `API_KEY` értéke.
4. Indítsd el a `Run due cloud checks` workflow-t kézzel egyszer, majd ellenőrizd a GitHub Actions naplóját és az API `checks`/`slo` végpontjait.
5. Hozz létre egy verziócímkét (`v1.0.0` formátumban). A sikeres tesztek után a CI verziózott konténerképet publikál a GHCR-be, SBOM-ot készít, és GitHub Release-t hoz létre.

Az ingyenes csomag korlátai miatt a felhőben a GitHub Actions időzített workflow 30 percenként ébreszti fel az API-t, és az esedékes próbákat indítja. A `render.yaml` csak az API-t telepíti; a helyi Compose-ban külön worker végzi az ütemezést, továbbá helyben elérhető a Prometheus/Grafana. A felhőszolgáltatás hidegindulása és az időzített workflow késése miatt ez bemutató célú, nem folyamatos üzemre vagy pontos gyakoriságra alkalmas.

**Ingyenes csomagok és tartós adatok:** a Render ingyenes web service 15 perc inaktivitás után leállhat és ébredéskor késleltetett, a Render ingyenes Postgres adatbázis pedig 30 nap után lejár; ezért az adatbázishoz Neont használjuk. A Neon Free tartós, de inaktivitáskor 5 perc után skálázódik nullára. A feltételek változhatnak: indulás előtt ellenőrizd a szolgáltatók aktuális ár- és kvótaoldalát. Fizetős erőforrást ne hozz létre.

## Kiadás és visszaállítás

- Pull request és `main` push esetén a CI lintel, két Python-verzión futtat tesztet, auditálja a runtime-függőségeket, Trivyvel forrás-titokvizsgálatot és konténer-vulnerability vizsgálatot végez. Az SBOM CI artifactként letölthető.
- Renderen a kívánt állapot forrása a Gitben tárolt `render.yaml`; a CI sikerét követő commit automatikusan települ.
- `v*` címkén a CI először megvizsgálja és SBOM-mal látja el a konténerképet, majd ugyanazt a vizsgált image-et tölti fel GHCR-be és GitHub Release-t készít a hozzá tartozó SBOM-mal.
- Felhőben a Render felületének **Rollback** műveletével állj vissza az egyik korábbi telepítésre. A free csomag rollback-előzménye korlátozott; hosszabb távú kiadási nyilvántartást a Git-címkék és a GitHub Release-ek adnak.
- Helyi Compose telepítésnél a visszaállítás Git-revertből reprodukálható: állítsd vissza a kívánt commitot, majd futtasd újra a `docker compose up --build -d` parancsot.
- A GitHub Release artifactjait a projekt verziócímkéje azonosítja; a GHCR csomag láthatóságát a GitHubon külön kell beállítani, ha nyilvános letöltés szükséges.

## Mentés és visszaállítás

A lokális PostgreSQL adatai Docker named volume-ban vannak, és konténer-újraindításkor megmaradnak. Külön mentés készítéséhez:

```powershell
New-Item -ItemType Directory -Force backups
docker compose --profile ops run --rm db-tools 'pg_dump --format=custom --file=/backups/uptime.dump'
```

Visszaállítás előtt állítsd le az API-t és a workert; a céladatbázis jelenlegi adatai felülíródhatnak:

```powershell
docker compose stop api worker
docker compose --profile ops run --rm db-tools 'pg_restore --clean --if-exists --no-owner --dbname="$PGDATABASE" /backups/uptime.dump'
docker compose start api worker
```

Az eljárást a beadás előtt próbáld ki egy tesztmentésen, és jegyezd fel a tényleges eredményt. A `backups` mappa nincs verziókezelve. Neon Free nem nyújt fizetős szintű ütemezett pillanatképet; kritikus adatnál készíts külső `pg_dump` mentést, és a Neon aktuális mentési/export lehetőségeit is ellenőrizd.

## Architektúra és dokumentáció

- [Architektúra és technológiai döntések](docs/architecture.md)
- [Felhasználói folyamatok](docs/user-flows.md)
- [Üzemeltetés, megfigyelhetőség és helyreállítás](docs/operations.md)
- [AI-használat szakmai ellenőrzése](docs/ai-use.md)

## Korlátok

Az API egyfelhasználós beadandóhoz készült, nem rendelkezik többfelhasználós jogosultságkezeléssel. A publikus cloud példányt csak saját API-kulccsal használd, és ne ossz meg benne titkot. A DNS-feloldás ellenőrzése, privát címek tiltása és átirányítások elutasítása csökkenti a kockázatot, de nem helyettesít egy production egress tűzfalat; DNS-rebinding elleni hálózati garanciát a demó nem ad.
