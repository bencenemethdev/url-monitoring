# Architektúra és döntések

## Rendszerkép

```text
Kliens --Bearer API key--> FastAPI --SQLAlchemy/Alembic--> PostgreSQL
                               ^                              ^
                               |                              |
                          /metrics                       HTTP checks
                               |                              |
                     Prometheus <--- worker -----------------+
                         |
                       Grafana
```

Helyben a Docker Compose API-, worker- és PostgreSQL-konténert, valamint Prometheus/Grafana megfigyelhetőségi stacket futtat. API és worker külön folyamat, így egy worker-újraindítás nem szakítja meg az API kiszolgálását. A beállítások környezeti változókból érkeznek; a tartós adat PostgreSQL volume-ban marad.

A felhőpéldány a Render Blueprintben deklarált API-ból, és a Neonban tárolt PostgreSQL-ből áll. A GitHub Actions időzített workflow hívja a védett esedékes-próba végpontot, mert a Render ingyenes csomagja nem biztosít ingyenes folyamatos background worker szolgáltatást. A helyi és cloud telepítés eltérő ütemezési útját, hidegindítását és korlátait a README dokumentálja.

## Fő adat- és API-folyamat

- `monitors`: URL, név, intervallum, engedélyezett állapot és utolsó ellenőrzés ideje.
- `checks`: időbélyeg, HTTP-státusz, sikeresség, latencia és hibaleírás.
- `POST /monitors`: monitor validálása és tartós létrehozása.
- `POST /monitors/{id}/checks`: kézi ellenőrzés.
- `GET /monitors/{id}/checks`: időrendi mérési előzmény.
- `GET /monitors/{id}/slo`: a megadott ablakban mért sikeres próbák aránya; üres ablaknál az eredmény `null`, nem hamis 100%.
- `/internal/checks/run-due`: API-kulcsot igénylő belső útvonal, melyet helyben a worker, felhőben az Actions időzítő hív.
- `/health` és `/ready`: folyamat- és adatbázis-készültségi ellenőrzés.

## Indokolt technológiai döntések

| Döntés | Indok |
|---|---|
| FastAPI és Python | Kis API-felület, automatikus OpenAPI dokumentáció, gyorsan átlátható tesztelés. |
| PostgreSQL és Alembic | Valódi tartós adattárolás és verziózott, visszakövethető sémamigráció. |
| Külön worker Compose alatt | A hálózati próbák nem terhelik az API-kéréseket; a worker újraindítása önállóan demonstrálható. |
| SQLite csak tesztben | A tesztek determinisztikusak és felhő nélkül futnak; a lokális és cloud szolgáltatás ugyanazt a PostgreSQL-adatmodellt használja. |
| Docker Compose | Egyetlen deklaratív fájlból reprodukálható a többkonténeres helyi környezet; a portok csak loopback interfészre vannak kötve. Python-függőségek lockoltak, a fő Docker image-ek digest alapján pineltek. |
| Render Blueprint + Neon | Gitben tárolt cloud-kívánt állapot és külső URL, ingyenes webszolgáltatás és külön tartós PostgreSQL. A szolgáltatói csomaglimit miatt a felhőütemező Actions workflow. |
| Prometheus + Grafana | Szabványos metrikagyűjtés, provisioning fájlok és verziókezelt dashboard. A SLI metrika tartós check-adatokból képződik, nem csak worker-memóriából. |
| API-key bearer auth | Egyéni projekt egyszerű, titokmentes konfigurálása; write, read, manual check és cloud scheduled check védelem. Nincs felhasználókezelés. |

## Biztonsági határok és ismert eltérések

- A `.env`, mentések és helyi adatfájlok `.gitignore` alatt vannak. A mintafájlban csak helyi, nem valós helyőrző van; felhőtitkok a szolgáltató konfigurációjába vagy GitHub Secrets-be kerülnek.
- URL-séma csak HTTP(S) lehet; hitelesítési adat, localhost, `.local`, illetve nem publikus IP tiltott. A checker feloldáskor minden IP-címet ellenőriz, és nem követ redirectet.
- API-kulcs nélkül a monitor-végpontok 401-et adnak. A `/metrics` aggregált adatokat ad, monitor-URL-t vagy titkot nem.
- A DNS validálás és az HTTP-kérés között feloldási versenyállapot lehetséges; a demó nem ad hálózati egress izolációt, ezért csak saját vagy engedéllyel figyelt URL-t használj.
- A CI két Python-verziót tesztel; külön Python 3.12 job auditálja a runtime dependency-ket. Forrás-titokvizsgálat és konténervizsgálat fut, SBOM válik elérhetővé. A verziózott release során ugyanazt a megvizsgált image-et teszi GHCR-be, miközben Render az ellenőrzött repository commitból épít. Ez Gitben deklarált desired-state + CI-gated CD, nem folyamatos, klaszterszintű GitOps reconciler.
- Nincs felhő-IaC provisioner (pl. Terraform), mert a választott beadandóhoz a Render Blueprint, Compose és deklaratív app-konfiguráció kisebb, könnyen reprodukálható határ. Ezt technológiai alternatívaként dokumentáljuk.
