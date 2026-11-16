# PlateShare

A shared household meal planner: plan meals together, flag dietary conflicts,
and generate one combined shopping list.

**Live site:** https://plateshare1.onrender.com/

## Local setup
1. `python -m venv .venv` then activate it
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env`
4. `flask --app wsgi run`

## Run tests
`pytest`

## Run with Docker
```
docker build -t plateshare .
docker run -p 10000:10000 plateshare
```
