# masterblogApi

A small blog REST API built with Flask, plus a simple frontend that uses it.

- **backend/** – the API (port 5002), stores posts in `backend/posts.json`
- **frontend/** – a web page (port 5001) that talks to the API

## Run it
```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

python3 backend/backend_app.py      # API:      http://localhost:5002/api/posts
python3 frontend/frontend_app.py    # Frontend: http://localhost:5001
```
API documentation (Swagger UI): http://localhost:5002/api/docs

In the frontend, enter the API base URL (default `http://127.0.0.1:5002/api`) and click **Load Posts**.

## Endpoints
A post has `id`, `title`, `content`, `author` and `date` (`YYYY-MM-DD`).

| Method | Path | Description |
|---|---|---|
| GET | `/api/posts` | List posts. Optional `sort` (`title`, `content`, `author`, `date`) and `direction` (`asc`, `desc`). Dates sort as real dates. |
| POST | `/api/posts` | Add a post. `title` and `content` are required; `author` (default "Unknown") and `date` (default today) are optional. Returns 201. |
| PUT | `/api/posts/<id>` | Update any of `title`, `content`, `author`, `date`. |
| DELETE | `/api/posts/<id>` | Delete a post. |
| GET | `/api/posts/search` | Case-insensitive search with `title`, `content`, `author`, `date` (one field each) or `q` (all fields). |

Errors are returned as JSON: 400 for bad input, 404 for an unknown post, 500 if the posts file is unreadable.
