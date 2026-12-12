# Descreened Survey Dashboard

This is a test insertion into the repo to check

The current site is the static results dashboard. Run `npm start` and open `http://localhost:4173`.

## Project layout

- `index.html`, `src/`, and `public/` contain the current dashboard and its data.
- `screentime/web/survey/` is reserved for the survey page.
- `screentime/web/results/` is reserved for the connected results page.
- `screentime/web/shared/` and `screentime/web/archive/` are reserved for shared assets and the historical dashboard.
- `screentime/survey/`, `screentime/results/`, `screentime/archive/`, `screentime/processing/`, and `screentime/migrations/` are reserved for backend, analysis, and database code.
- `tests/` is for automated tests; `data/` is for project data; `docs/` is for documentation; `.github/workflows/` is for automation.
- `docs/dashboard-reference.md` describes the current static dashboard.
- `backend/` contains the original backend files, preserved for review.

Some folders contain work in progress; the current root dashboard is still a static site. `.gitkeep` files let Git keep empty folders.

## Data note

The current dashboard loads profile-level data into the browser. Review access and sharing before publishing it.
