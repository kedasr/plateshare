# PlateShare

A shared household meal planner. Roommates and families plan meals together,
get warned when a meal clashes with someone's dietary needs, and shop from one
combined list.

- **Live site:** _paste your Render URL here_
- **GitHub repository:** _paste your repository URL here_

## Features

- **Accounts:** sign up, log in, and log out with hashed passwords
- **Households:** create a household, share its invite code, and join with a code
- **Dietary needs:** each member picks their restrictions (vegetarian, vegan, peanut-free, gluten-free, dairy-free)
- **Recipes:** a shared household library with ingredients, amounts, and units
- **Meal plan:** a weekly calendar for breakfast, lunch, and dinner
- **Conflict warnings:** meals that clash with a member's restrictions are flagged, on the plan and on the recipe page
- **Shopping list:** built automatically from the week's meals, with matching ingredients merged and a shared check-off list

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Server-rendered HTML, CSS, and a little JavaScript (Jinja templates) |
| Backend | Python and Flask (Flask-Login, Flask-WTF, Flask-SQLAlchemy) |
| Database | PostgreSQL on Render (SQLite for local development) |
| Testing | pytest, with GitHub Actions running the tests on every push |
| Container | Docker |
| Hosting | Render |

Architecture and database diagrams are in `docs/PlateShare_diagrams.pdf`.

## Run it locally

1. Create and activate a virtual environment:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   On Windows, activate with `.venv\Scripts\activate`.
2. Install the packages:
   ```
   python -m pip install -r requirements.txt
   ```
3. Start the app:
   ```
   python -m flask --app wsgi run
   ```
4. Open http://127.0.0.1:5000 and create an account.

With no settings, the app uses a development secret key and a local SQLite file.
To change that, set the environment variables listed below before step 3.
The starter dietary restrictions and flagged ingredients are added automatically
the first time the app starts.

## Run the tests

```
python -m pytest
```

The tests use an in-memory database, so they never touch your real data.

## Run with Docker

```
docker build -t plateshare .
docker run -p 10000:10000 plateshare
```

Then open http://localhost:10000.

## Environment variables

| Name | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Signs login sessions and form tokens. Set a long random value in production. | a development-only key |
| `DATABASE_URL` | Database connection URL. Postgres URLs are supported. | `sqlite:///plateshare.db` |
| `PORT` | Port the container listens on. Render sets this automatically. | `10000` |

## Deploying to Render

1. Create a **PostgreSQL** database on Render and copy its **Internal Database URL**.
2. Create a **Web Service** from this GitHub repository, choose the **Docker** runtime, and use the same region as the database.
3. Add the environment variables `DATABASE_URL` (the internal URL) and `SECRET_KEY`.
4. Deploy. Render rebuilds the service on every push to `main`.

## Project layout

```
app/
  __init__.py        app factory
  config.py          settings read from environment variables
  models.py          database tables
  seed.py            starter restrictions and flagged ingredients
  units.py           quantity parsing and the unit list
  errors.py          friendly error pages
  routes/            auth, households, profile, recipes, meal plan, shopping list
  services/          conflict checker and shopping list merger
  templates/         HTML pages
tests/               automated tests
Dockerfile           container build
wsgi.py              entry point for gunicorn
```

## How it works

- **Routes stay thin.** Business rules live in `app/services/`: the conflict checker compares each member's restrictions with the flagged ingredients in a recipe, and the shopping list merger adds up amounts that share an ingredient and unit.
- **Household isolation.** Every query for recipes, meals, and shopping items is filtered by the signed-in user's household, and other households' records return a 404.
- **Security.** Passwords are hashed with PBKDF2, every form carries a CSRF token, logout only works as a POST, and session cookies are HTTP-only (and secure on Render).

## Testing

The suite covers sign-up and login, household creation and joining, dietary
needs, recipe validation and editing, the weekly meal plan, conflict detection,
ingredient merging, the shopping list, CSRF protection, and household isolation.
A test also checks that every form in the templates includes a CSRF token.

## Known limitations

- Conflict checks match ingredient names exactly, so "chicken breast" is not flagged as chicken.
- Units are not converted, so "2 cup rice" and "1 lb rice" appear as separate shopping lines.
- Recipe amounts are not scaled by servings, and each planned meal counts as one full batch.
- Tables are created automatically, but changing an existing table later needs a migration tool such as Flask-Migrate.
- Render's free tier sleeps after a period of no traffic, and free databases expire after a limited time.
