# Running it

You need Python 3.13 with `uv`, Node 24, and Pandoc.

Build the page once, from `frontend`:

```powershell
npm install; npm run build
```

Start the server, from `backend`:

```powershell
uv run uvicorn app.main:app
```

Then open http://127.0.0.1:8000. The demo lesson needs no AI key.

To make lessons from your own LaTeX, copy `backend/.env.example` to `backend/.env`, add a key, and restart. Then send a paper:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/lessons -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes((@{ title = "My paper"; tex = [IO.File]::ReadAllText("C:\path\to\paper.tex") } | ConvertTo-Json)))
```

The answer holds an `id`. Open `http://127.0.0.1:8000/?lesson=<id>`. It also lists anything that could not be turned into a lesson.

The server has no accounts, so don't put it on the internet as it is.

## Tests

- `uv run pytest` in `backend`
- `npm test` and `npx playwright test` in `frontend` (uses Chrome)
