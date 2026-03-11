from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
import sqlite3
import hashlib
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-in-production-please")

# ─── Admin credentials (hashed) ───────────────────────────────
# Default: admin / admin123
# To change: run `python hash_password.py` and paste the hash below
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.environ.get(
    "ADMIN_PASSWORD_HASH",
    "240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9"  # admin123
)

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Будь ласка, увійдіть.", "error")
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated

def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


# ─── Public routes ────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/categories")
def categories():
    conn = get_db_connection()
    categories = conn.execute("SELECT * FROM categories").fetchall()
    conn.close()
    return render_template("categories.html", categories=categories)

@app.route("/category/<int:id>")
def movies(id):
    conn = get_db_connection()
    movies = conn.execute("SELECT * FROM movies WHERE category_id = ?", (id,)).fetchall()
    category = conn.execute("SELECT * FROM categories WHERE id = ?", (id,)).fetchone()
    conn.close()
    return render_template("movies.html", movies=movies, category=category)

@app.route("/movie/<int:id>")
def movie(id):
    conn = get_db_connection()
    movie = conn.execute("SELECT * FROM movies WHERE id = ?", (id,)).fetchone()
    conn.close()
    return render_template("movie.html", movie=movie)


# ─── Auth routes ──────────────────────────────────────────────

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if (username == ADMIN_USERNAME and
                hash_password(password) == ADMIN_PASSWORD_HASH):
            session["admin_logged_in"] = True
            session.permanent = False
            next_url = request.args.get("next") or url_for("admin")
            flash("Ласкаво просимо!", "success")
            return redirect(next_url)

        flash("Невірний логін або пароль.", "error")

    return render_template("login.html")


@app.route("/admin/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Ви вийшли з системи.", "success")
    return redirect(url_for("login"))


# ─── Admin routes (protected) ─────────────────────────────────

@app.route("/admin")
@login_required
def admin():
    conn = get_db_connection()
    movies = conn.execute(
        "SELECT movies.*, categories.name as category_name FROM movies "
        "LEFT JOIN categories ON movies.category_id = categories.id"
    ).fetchall()
    categories = conn.execute("SELECT * FROM categories").fetchall()
    conn.close()
    return render_template("admin.html", movies=movies, categories=categories)


@app.route("/admin/movie/add", methods=["GET", "POST"])
@login_required
def admin_add_movie():
    conn = get_db_connection()
    categories = conn.execute("SELECT * FROM categories").fetchall()
    if request.method == "POST":
        title = request.form["title"].strip()
        description = request.form["description"].strip()
        poster = request.form["poster"].strip()
        category_id = request.form["category_id"]
        if title:
            conn.execute(
                "INSERT INTO movies(title, description, poster, category_id) VALUES(?,?,?,?)",
                (title, description, poster, category_id)
            )
            conn.commit()
            flash("Фільм додано!", "success")
            conn.close()
            return redirect(url_for("admin"))
        flash("Назва фільму обов'язкова.", "error")
    conn.close()
    return render_template("admin_movie_form.html", movie=None, categories=categories, action="add")


@app.route("/admin/movie/edit/<int:id>", methods=["GET", "POST"])
@login_required
def admin_edit_movie(id):
    conn = get_db_connection()
    movie = conn.execute("SELECT * FROM movies WHERE id = ?", (id,)).fetchone()
    categories = conn.execute("SELECT * FROM categories").fetchall()
    if request.method == "POST":
        title = request.form["title"].strip()
        description = request.form["description"].strip()
        poster = request.form["poster"].strip()
        category_id = request.form["category_id"]
        if title:
            conn.execute(
                "UPDATE movies SET title=?, description=?, poster=?, category_id=? WHERE id=?",
                (title, description, poster, category_id, id)
            )
            conn.commit()
            flash("Фільм оновлено!", "success")
            conn.close()
            return redirect(url_for("admin"))
        flash("Назва фільму обов'язкова.", "error")
    conn.close()
    return render_template("admin_movie_form.html", movie=movie, categories=categories, action="edit")


@app.route("/admin/movie/delete/<int:id>", methods=["POST"])
@login_required
def admin_delete_movie(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM movies WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Фільм видалено.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/category/add", methods=["POST"])
@login_required
def admin_add_category():
    name = request.form["name"].strip()
    if name:
        conn = get_db_connection()
        conn.execute("INSERT INTO categories(name) VALUES(?)", (name,))
        conn.commit()
        conn.close()
        flash("Категорію додано!", "success")
    else:
        flash("Назва категорії обов'язкова.", "error")
    return redirect(url_for("admin"))


@app.route("/admin/category/delete/<int:id>", methods=["POST"])
@login_required
def admin_delete_category(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM movies WHERE category_id = ?", (id,))
    conn.execute("DELETE FROM categories WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Категорію та її фільми видалено.", "success")
    return redirect(url_for("admin"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)

