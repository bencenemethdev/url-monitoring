# Neon beállítás és használat

## Kapcsolat

A projekt meglévő SQLAlchemy + Alembic adatbázisrétegét használja Neon PostgreSQL-lel. A Neon CLI a kapcsolt `production` branch változóit az ignorált `.env.local` fájlba tölti:

- `DATABASE_URL`: pooled kapcsolat az alkalmazás normál forgalmához.
- `DATABASE_URL_UNPOOLED`: direct kapcsolat Alembic migrációkhoz, dumpokhoz és restore-hoz.
- `NEON_BRANCH` és `NEON_BRANCH_ID`: diagnosztikai branch-metaadat.

Az alkalmazás nem használ Neon Auth, Functions, Object Storage vagy Data API szolgáltatást; ezekhez nincs szükség a jelenlegi Python FastAPI architektúrában.

## Lokális beállítás

A Neon CLI telepítése és a repository gyökerében futtatott inicializálás:

```powershell
npm i -g neon@latest
neon init -y --org-id org-holy-mouse-65261986 --project-id young-truth-78337353 --branch production --services postgres
neon deploy
```

A `neon.ts` a branch policyt, a `.neon` a projektkapcsolatot írja le; mindkettő közül csak a `neon.ts` kerül verziókezelésbe. A `.neon`, `.env.local` és `node_modules` ignorált.

## Alkalmazás és migráció

Az `app.config.Settings` betölti a lokális `.env.local`/`.env` fájlt, de a már beállított process environment változókat nem írja felül. Cloud környezetben ezért a szolgáltató által beadott változók maradnak elsődlegesek.

Az alkalmazás a pooled `DATABASE_URL`-t használja. Az Alembic `migrations/env.py` a `DATABASE_URL_UNPOOLED` értéket választja, és a Neon által adott `postgresql://` URL-t a projektben használt `psycopg` driverre alakítja.

Renderen mindkét változót be kell állítani:

- `DATABASE_URL`: Neon pooled connection string.
- `DATABASE_URL_UNPOOLED`: Neon direct/unpooled connection string.

## Ellenőrzés

```powershell
npm run build
ruff check app migrations tests
```

Az `npm run build` a `neon config plan` parancsot futtatja, tehát ellenőrzi, hogy a repositoryban lévő Neon policy egyezik-e a kapcsolt production branch állapotával.

A működést Dockerből futó E2E próba igazolta: migráció, `/health`, `/ready`, monitor létrehozás, kézi HTTP check és SLO lekérdezés sikeres volt. A próba ideiglenes monitorát a teszt végén töröltük.
