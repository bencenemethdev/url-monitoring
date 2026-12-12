# Felhasználói folyamatok

Az alábbi példák a README-ben megadott `$headers` és `$monitor` PowerShell-változókat használják.

## 1. Monitor felvétele és ellenőrzése

1. A felhasználó a `POST /monitors` útvonalon nevet, nyilvános HTTP(S) URL-t és ellenőrzési intervallumot ad meg.
2. A szolgáltatás elutasítja a hibás sémát, a beágyazott URL-hitelesítő adatot, a localhostot és a literális privát IP-t.
3. Az API `201`-gyel és az új monitor azonosítójával válaszol; az adat PostgreSQL-ben megmarad.
4. A worker az intervallum lejártakor ellenőrzést rögzít; a felhasználó `GET /monitors/{id}/checks` segítségével megtekinti.

Ellenőrzés: [test_monitor_flow_records_failure_recovery_and_slo](../tests/test_api.py) létrehozza a monitort, majd a mockolt célpontra két próbát indít.

## 2. Elérhetőség és SLO lekérdezése

1. A felhasználó `GET /monitors` segítségével áttekinti a monitorokat.
2. A `GET /monitors/{id}/checks` visszaadja a mérési előzményt.
3. A `GET /monitors/{id}/slo?window_hours=24` visszaadja a megfigyelt próbák számát, a sikeresek arányát és a 99%-os célhoz való viszonyt.
4. Ha az ablakban még nem történt próba, az elérhetőségi érték `null`, tehát nem keletkezik bizonyíték nélküli zöld állapot.

Hibás ablakméret vagy nem létező monitor esetén az API 422 vagy 404 választ ad. API-kulcs hiányában az adatvégpontok 401-et adnak.

## 3. Hiba és helyreállás igazolása

1. A teszt első mock-válasza 503, a második 200; külső rendszer vagy internet elérhetősége nem szükséges.
2. A worker mindkét eredményt külön rekordként tárolja és a monitor `last_checked_at` értékét frissíti.
3. A history először a friss 200-as sikert, majd az 503-as hibát mutatja.
4. Az SLO két próbából 50%-os rendelkezésre állást számol, a `within_target` hamis.

Reprodukció:

```powershell
pytest tests/test_api.py::test_monitor_flow_records_failure_recovery_and_slo
```

Ez demonstrálja az adatmegőrzést, a visszanyert működést és az SLI számítását. Nem szükséges valódi weboldalt leállítani.
