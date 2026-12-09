import json
import os
import re
import tempfile
import threading
from datetime import date, datetime

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_swagger_ui import get_swaggerui_blueprint

app = Flask(__name__)
CORS(app)  # This will enable CORS for all routes

SWAGGER_URL = "/api/docs"  # Swagger UI lives at e.g. http://localhost:5002/api/docs
API_URL = "/static/masterblog.json"  # The API definition file (backend/static/)

swagger_ui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={'app_name': 'Masterblog API'}
)
app.register_blueprint(swagger_ui_blueprint, url_prefix=SWAGGER_URL)

# Posts are stored in a JSON file next to this script, so they survive restarts
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "posts.json")

INITIAL_POSTS = [
    {"id": 1, "title": "First post", "content": "This is the first post.",
     "author": "John Doe", "date": "2023-06-07"},
    {"id": 2, "title": "Second post", "content": "This is the second post.",
     "author": "Jane Doe", "date": "2023-07-01"},
]

TEXT_FIELDS = ("title", "content", "author")
ALL_FIELDS = TEXT_FIELDS + ("date",)
DEFAULT_AUTHOR = "Unknown"

# Flask's dev server handles requests in threads; the lock keeps
# read-modify-write cycles on the file from interleaving.
file_lock = threading.RLock()


class StorageError(Exception):
    """Raised when the posts file cannot be read or written."""


# --------------------------------------------------------------------------
# Storage helpers
# --------------------------------------------------------------------------
def load_posts():
    """Read all posts from the JSON file.

    A missing file is created with the initial posts. A file that exists but is
    unreadable or not valid JSON raises StorageError and is NOT overwritten,
    so a damaged file can be repaired by hand instead of being lost.
    """
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            posts = json.load(file)
    except FileNotFoundError:
        posts = [dict(post) for post in INITIAL_POSTS]
        save_posts(posts)
        return posts
    except json.JSONDecodeError as error:
        raise StorageError("The posts file does not contain valid JSON.") from error
    except OSError as error:
        raise StorageError("The posts file could not be read.") from error

    if not isinstance(posts, list) or not all(isinstance(p, dict) and isinstance(p.get("id"), int)
                                               for p in posts):
        raise StorageError("The posts file has an unexpected structure.")
    return posts


def save_posts(posts):
    """Write all posts to the JSON file (via a temp file, so a crash can't corrupt it)."""
    directory = os.path.dirname(DATA_FILE)
    try:
        fd, temp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(posts, file, indent=4)
        os.replace(temp_path, DATA_FILE)
    except OSError as error:
        raise StorageError("The posts file could not be written.") from error


def generate_id(posts):
    """Return a new unique integer id (one higher than the current highest)."""
    return max((post["id"] for post in posts), default=0) + 1


def find_post_by_id(posts, post_id):
    """Return the post with the given id, or None if there is none."""
    return next((post for post in posts if post["id"] == post_id), None)


def is_valid_date(value):
    """True for real dates written as YYYY-MM-DD."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def sort_key(field):
    """Key function for sorting; dates compare as real dates, text ignores case."""
    if field == "date":
        def by_date(post):
            value = post.get("date")
            return datetime.strptime(value, "%Y-%m-%d").date() if is_valid_date(value) else date.min
        return by_date
    return lambda post: str(post.get(field, "")).lower()


# --------------------------------------------------------------------------
# Endpoints
# --------------------------------------------------------------------------
@app.route('/api/posts', methods=['GET'])
def get_posts():
    """List posts, optionally sorted with ?sort=title|content|author|date&direction=asc|desc."""
    sort_field = request.args.get("sort")
    direction = request.args.get("direction")

    if sort_field is not None and sort_field.lower() not in ALL_FIELDS:
        return jsonify({"error": f"Invalid sort field '{sort_field}'. "
                                 f"Use one of: {', '.join(ALL_FIELDS)}."}), 400
    if direction is not None and direction.lower() not in ("asc", "desc"):
        return jsonify({"error": f"Invalid direction '{direction}'. "
                                 "Use 'asc' or 'desc'."}), 400

    with file_lock:
        posts = load_posts()

    if sort_field is None:
        return jsonify(posts)  # original order

    reverse = direction is not None and direction.lower() == "desc"
    return jsonify(sorted(posts, key=sort_key(sort_field.lower()), reverse=reverse))


@app.route('/api/posts', methods=['POST'])
def add_post():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    # title and content are required
    missing = [field for field in ("title", "content")
               if not isinstance(data.get(field), str) or not data[field].strip()]
    if missing:
        return jsonify({"error": "Missing or empty required field(s).",
                        "missing_fields": missing}), 400

    # author and date are optional, but must be valid if given
    invalid = []
    if "author" in data and (not isinstance(data["author"], str) or not data["author"].strip()):
        invalid.append("author")
    if "date" in data and not is_valid_date(data["date"]):
        invalid.append("date")
    if invalid:
        return jsonify({"error": "Invalid value(s): author must be non-empty text, "
                                 "date must be a real date as YYYY-MM-DD.",
                        "invalid_fields": invalid}), 400

    with file_lock:
        posts = load_posts()
        new_post = {"id": generate_id(posts),
                    "title": data["title"].strip(),
                    "content": data["content"].strip(),
                    "author": data["author"].strip() if "author" in data else DEFAULT_AUTHOR,
                    "date": data["date"] if "date" in data else date.today().isoformat()}
        posts.append(new_post)
        save_posts(posts)
    return jsonify(new_post), 201


@app.route('/api/posts/<int:post_id>', methods=['DELETE'])
def delete_post(post_id):
    with file_lock:
        posts = load_posts()
        post = find_post_by_id(posts, post_id)
        if post is None:
            return jsonify({"error": f"Post with id {post_id} was not found."}), 404
        posts.remove(post)
        save_posts(posts)
    return jsonify({"message": f"Post with id {post_id} has been deleted successfully."}), 200


@app.route('/api/posts/<int:post_id>', methods=['PUT'])
def update_post(post_id):
    with file_lock:
        posts = load_posts()
        post = find_post_by_id(posts, post_id)
        if post is None:
            return jsonify({"error": f"Post with id {post_id} was not found."}), 404

        # An empty body means "change nothing"; anything else must be a JSON object
        data = request.get_json(silent=True) if request.data else {}
        if not isinstance(data, dict):
            return jsonify({"error": "Request body must be a JSON object."}), 400

        # All fields are optional, but if given they must be valid
        invalid = [field for field in TEXT_FIELDS
                   if field in data and (not isinstance(data[field], str) or not data[field].strip())]
        if "date" in data and not is_valid_date(data["date"]):
            invalid.append("date")
        if invalid:
            return jsonify({"error": "Invalid value(s): title, content and author must be "
                                     "non-empty text, date must be a real date as YYYY-MM-DD.",
                            "invalid_fields": invalid}), 400

        for field in TEXT_FIELDS:
            if field in data:
                post[field] = data[field].strip()
        if "date" in data:
            post["date"] = data["date"]
        save_posts(posts)
    return jsonify(post), 200


@app.route('/api/posts/search', methods=['GET'])
def search_posts():
    """Search posts (case-insensitive, substring match).

    ?title=, ?content=, ?author= and ?date= look in that one field.
    ?q= looks in all four fields. A post matches if ANY given term matches.
    With no terms at all, every post is returned.
    """
    terms = {field: request.args.get(field, "").strip().lower() for field in ALL_FIELDS}
    terms = {field: term for field, term in terms.items() if term}
    any_term = request.args.get("q", "").strip().lower()

    with file_lock:
        posts = load_posts()

    if not terms and not any_term:
        return jsonify(posts)

    def matches(post):
        if any(term in str(post.get(field, "")).lower() for field, term in terms.items()):
            return True
        return bool(any_term) and any(any_term in str(post.get(field, "")).lower()
                                      for field in ALL_FIELDS)

    return jsonify([post for post in posts if matches(post)])


# --------------------------------------------------------------------------
# Error handlers
# --------------------------------------------------------------------------
@app.errorhandler(StorageError)
def storage_error(error):
    return jsonify({"error": str(error)}), 500


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({"error": "Method not allowed."}), 405


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5002, debug=True)
