
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret-key"
DB = "blog.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    );
    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        author_id INTEGER,
        title TEXT,
        content TEXT,
        visibility TEXT,
        tags TEXT,
        created TEXT
    );
    CREATE TABLE IF NOT EXISTS follows (
        follower INTEGER,
        followed INTEGER
    );
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id INTEGER,
        author_id INTEGER,
        content TEXT,
        created TEXT
    );
    """)
    conn.commit()
    conn.close()

init_db()

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

class User(UserMixin):
    def __init__(self, id, username, password):
        self.id = id
        self.username = username
        self.password = password

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    if user:
        return User(user["id"], user["username"], user["password"])
    return None

@app.route("/")
def index():
    conn = get_db()
    tag = request.args.get("tag")
    if tag:
        posts = conn.execute(
            "SELECT posts.*, users.username FROM posts JOIN users ON posts.author_id=users.id WHERE visibility='public' AND tags LIKE ?",
            (f"%{tag}%",)
        ).fetchall()
    else:
        posts = conn.execute(
            "SELECT posts.*, users.username FROM posts JOIN users ON posts.author_id=users.id WHERE visibility='public'"
        ).fetchall()
    conn.close()
    return render_template("index.html", posts=posts)

@app.route("/feed")
@login_required
def feed():
    conn = get_db()
    posts = conn.execute("""
        SELECT posts.*, users.username FROM posts
        JOIN users ON posts.author_id=users.id
        WHERE author_id IN (SELECT followed FROM follows WHERE follower=?)
    """, (current_user.id,)).fetchall()
    conn.close()
    return render_template("index.html", posts=posts)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])
        conn = get_db()
        conn.execute("INSERT INTO users (username,password) VALUES (?,?)",(username,password))
        conn.commit()
        conn.close()
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password"],password):
            login_user(User(user["id"],user["username"],user["password"]))
            return redirect(url_for("index"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("index"))

@app.route("/post/new", methods=["GET","POST"])
@login_required
def new_post():
    if request.method=="POST":
        conn = get_db()
        conn.execute(
            "INSERT INTO posts (author_id,title,content,visibility,tags,created) VALUES (?,?,?,?,?,?)",
            (current_user.id, request.form["title"], request.form["content"],
             request.form["visibility"], request.form["tags"], datetime.now())
        )
        conn.commit()
        conn.close()
        return redirect(url_for("index"))
    return render_template("post.html")

@app.route("/follow/<int:user_id>")
@login_required
def follow(user_id):
    conn = get_db()
    conn.execute("INSERT INTO follows (follower,followed) VALUES (?,?)",(current_user.id,user_id))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/comment/<int:post_id>", methods=["POST"])
@login_required
def comment(post_id):
    conn = get_db()
    conn.execute(
        "INSERT INTO comments (post_id,author_id,content,created) VALUES (?,?,?,?)",
        (post_id,current_user.id,request.form["content"],datetime.now())
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/delete/<int:post_id>")
@login_required
def delete(post_id):
    conn = get_db()
    conn.execute("DELETE FROM posts WHERE id=? AND author_id=?",(post_id,current_user.id))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
