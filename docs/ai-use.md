# AI-használat szakmai ellenőrzése

AI-támogatás a beadandó tervezéséhez, implementációjához és dokumentálásához történt. A készítő felelőssége a működés ellenőrzése, a beadott anyag megértése és saját szavakkal történő bemutatása. Valódi hozzáférési adatot vagy titkot nem adtunk át.

| AI-támogatott javaslat | Ellenőrzés / szakmai döntés |
|---|---|
| FastAPI, PostgreSQL, worker és Compose használata | A rendszer API, tartós adatot és tényleges HTTP-próbát igényel; a Compose több folyamatot reprodukál. A CI teszteli az adatfolyamot. |
| Check history és próbákból számolt SLI/SLO | A hibát és helyreállást 503/200 mock válaszokkal teszteljük; az SLO teszt konkrét mintaszámot és 50%-os eredményt ellenőriz. |
| Render és Neon ingyenes csomag | Hivatalos szolgáltatói ár/korlát oldalak ellenőrizve; Render Free Postgres lejárati korlátja miatt Neon került kiválasztásra. A csomagfeltételeket telepítés előtt újra ellenőrizni kell. |
| URL-cél ellenőrzése és API-kulcs | Unit teszt tiltja a privát IP-t, localhostot és credential URL-t; hiányzó API-kulcs 401-et eredményez. A DNS-rebinding és az egress tűzfal hiánya dokumentált korlát. |
| Mentési és visszaállítási parancs | Külön Compose környezetben próbáltam ki `pg_dump`/`pg_restore`-ral: a törölt `restore-probe` rekord visszaállt és API-n lekérdezhető lett. A saját beadás előtt érdemes újra lefuttatni, ha változott az adatbázis vagy a parancs. |

## Beadás előtti saját ellenőrzőlista

- A tesztek, lint, dependency audit és Docker build sikeres helyi futása.
- A monitor létrehozás, hiba/helyreállás és SLO eredmény magyarázata.
- A Render/Neon free limit, GitHub workflow és titokkezelés saját ellenőrzése.
- Mentés-visszaállítási próba eredményének hozzáírása.
- Minden felhasznált megoldás indoklása saját szavakkal; AI által generált, át nem nézett állítás ne kerüljön a végleges beadásba.
