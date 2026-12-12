# Yatrii integrated project

This bundle combines the Next.js frontend from bhuvan-sirse/Yaartrii (699e889), the Karnataka catalogue and the existing FastAPI chatbot and itinerary services.

## Deploy on Vercel

1. Create a **libSQL database** on Turso and generate a read/write database token. Copy the libsql:// database URL.
2. Import this GitHub repository in Vercel. Choose the **repository root (.)** as Root Directory. Leave the build and install commands at their defaults. The root vercel.json declares the website, catalogue and FastAPI services.
3. In Vercel Project Settings → Environment Variables, add **TURSO_DATABASE_URL** and **TURSO_AUTH_TOKEN** to the backend service (or to the project). Supply values for each deployment environment you use. Use a separate database for previews when you need isolated test data. For Gemini features also set **GEMINI_API_KEY** and optionally **GEMINI_MODEL**. These are server-side settings.
4. Select Deploy. Open /travel-api/health and /ai-api/health on the resulting domain. In Transportation, create a demo reservation and reload My bookings to verify the database connection.

Vercel routes /travel-api/* to the catalogue and /ai-api/* to FastAPI on the same domain. The production frontend can prerender destination pages without an HTTP call to another build service. Local development still supports file-backed SQLite and the Windows launcher.

[Import a Git repository](https://vercel.com/new) · [Vercel Services](https://vercel.com/docs/services) · [Turso Python driver](https://docs.turso.tech/sdk/python/quickstart)

## Run on Windows

Install Node.js 22.13 or newer, npm, and Python 3.15 with the Windows Python launcher. Extract the whole ZIP first. Double-click start.cmd. The first launch creates a Python environment and installs the locked dependencies. Open http://127.0.0.1:3000 and leave the terminal open. Ctrl+C stops the app.

For live AI responses, put your Gemini configuration in backend/.env (use backend/.env.example as a template or copy your existing Yaartri backend/.env). The catalogue works without a key. SQLite stores plans and chat sessions under backend/data. Use the same browser and origin to keep access to your saved plans.

## Services

| Port | Service |
| --- | --- |
| 3000 | Next.js. Explore and destination detail use the catalogue guide. Stays and Food support search, destination filters and pagination. Assistant and Trip Planner offer the local guide and optional Gemini mode. |
| 8000 | Node catalogue. GET /api/guide serves the original illustrated destination pages. GET /api/destinations, /api/stays, /api/food and /api/restaurants expose the expanded directory. |
| 8001 | FastAPI. Open /docs for chat, itinerary, transport, profile and demo reservation endpoints. |

The frontend proxies /travel-api to the catalogue and /ai-api to FastAPI. Configure CATALOGUE_URL or AI_URL for separate hosts. Keep the catalogue running while building the frontend with npm run build from frontend. For backend tests run python -m pytest backend/tests from the project root using the installed backend environment.

The catalogue is a directory snapshot. Stay relationships distinguish direct destination matches and same-district candidates. Prices and availability depend on source coverage. The project has no external reservation or payment provider.


## Using the completed modules

- Festivals lists eight source-linked entries from Karnataka Tourism. Search by festival, place or month. Dates with years apply to that edition.
- Transportation offers eight fictional bus, train and shared-cab departures. Select a route, date and passenger count to confirm a demo reservation. My bookings shows the reference, total and status, and supports cancellation. No payment or external ticket is issued.
- Budget estimates accommodation by room-night and food and transport by person-day. Save an estimate to reopen it in this browser.
- Language helper is a searchable English, Kannada and Hindi travel phrasebook with pronunciation guides.
- Traveller profile saves a display name and home city using the browser's owner token. The same token controls access to reservations and Gemini itineraries.
- The local guide answers catalogue questions and creates day plans without an API key. Locally generated plans appear in Saved trips in the same browser. Gemini mode uses the configured provider and persists generated itineraries in SQLite.

Festival sources and descriptions are stored in catalogue/data/festivals.json. Source links open the Karnataka Department of Tourism's pages.


## Current production routing

The public site uses the yaartrii Vercel project. Its project-level rewrite forwards /ai-api/* on yaartrii.vercel.app to the web project for the same repository. Production Turso and Gemini variables are configured on web. Keep both projects connected to main. For a new standalone deployment, set the variables on that deployment as described above.
