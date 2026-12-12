# Descreened Survey Dashboard

The current site is the static results dashboard. Run `npm start` and open `http://localhost:4173`.

## Project layout

- `index.html`, `src/`, and `public/` contain the current dashboard and its data.
- `screentime/web/survey/` is reserved for the survey page.
- `screentime/web/results/` contains the connected results page and its static assets (`/assets/results/`).
- `screentime/web/shared/` and `screentime/web/archive/` are reserved for shared assets and the survey dashboard.
- `screentime/survey/`, `screentime/results/`, `screentime/archive/`, `screentime/processing/`, and `screentime/migrations/` contain backend, analysis, and database code.
- `tests/` and `backend/` contain automated tests; `data/` is for project data; `.github/workflows/` is for automation.

Some folders contain work in progress; the current root dashboard is still a static site. `.gitkeep` files let Git keep empty folders.

## Data note

The current dashboard loads profile-level data into the browser. Review access and sharing before publishing it.
