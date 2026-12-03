from fastapi import FastAPI, Depends, Form, Request, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from .database import initialize_db, get_db
import sqlite3

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="aero") #Session cookie for login
templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
initialize_db()

#Login access
class NotLoggedIn(Exception):
    pass

@app.exception_handler(NotLoggedIn)
async def redirect_to_login(req: Request, exc: NotLoggedIn):
    return RedirectResponse("/login", status_code=303)

def get_current_user(req: Request, db: sqlite3.Connection = Depends(get_db)):
    user_id = req.session.get("user_id")
    if user_id is None:
        raise NotLoggedIn()

    user = db.execute(
        "SELECT id, username, email, role FROM users WHERE id = ?",
        (user_id,)).fetchone()

    if user is None:
        raise NotLoggedIn()

    return user

#Forum 
#Retrieve posts
@app.get("/")
def home(req: Request, user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    posts = db.execute(
        """
        SELECT posts.id, posts.title, posts.created_at, users.username
        FROM posts JOIN users ON posts.user_id = users.id
        ORDER BY posts.id DESC
        """
    ).fetchall()
    return templates.TemplateResponse(req, "home.html", {"user": user, "posts": posts})

#Creating forum posts
@app.post("/posts")
def create_post(
    title: str = Form(...),
    body: str = Form(...),
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    db.execute(
        "INSERT INTO posts (user_id, title, body) VALUES (?, ?, ?)",
        (user["id"], title, body),
    )
    db.commit()
    return RedirectResponse("/", status_code=303)

#Viewing posts & comments
@app.get("/posts/{post_id}")
def view_post(
    post_id: int,
    req: Request,
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    post = db.execute(
        """
        SELECT posts.*, users.username FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.id = ?
        """,
        (post_id,),
    ).fetchone()

    if post is None:
        raise HTTPException(status_code=404, detail="Post cannot be found")

    comments = db.execute(
        """
        SELECT comments.id, comments.body, comments.created_at,
        comments.user_id, users.username FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.post_id = ?
        ORDER BY comments.id ASC
        """, (post_id,),
    ).fetchall()
    return templates.TemplateResponse(
        req, "post.html", {"user": user, "post": post, "comments": comments}
    )

#Delete posts
@app.post("/posts/{post_id}/delete")
def delete_post(
    post_id: int,
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    if user["role"] == "admin":
        db.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    else:
        db.execute(
            "DELETE FROM posts WHERE id = ? AND user_id = ?", (post_id, user["id"])
        )
    db.commit()
    return RedirectResponse("/", status_code=303)

#Create comments
@app.post("/posts/{post_id}/comments")
def create_comment(
    post_id: int,
    body: str = Form(...),
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    db.execute(
        "INSERT INTO comments (post_id, user_id, body) VALUES (?, ?, ?)",
        (post_id, user["id"], body),
    )
    db.commit()
    return RedirectResponse(f"/posts/{post_id}", status_code=303)

#Delete comments
@app.post("/posts/{post_id}/comments/{comment_id}/delete")
def delete_comment(
    post_id: int,
    comment_id: int,
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    if user["role"] == "admin":
        db.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    else:
        db.execute(
            "DELETE FROM comments WHERE id = ? AND user_id = ?",
            (comment_id, user["id"]),
        )
    db.commit()
    return RedirectResponse(f"/posts/{post_id}", status_code=303)


#Registration
@app.get("/register")
def register_page(req: Request):
    return templates.TemplateResponse(req, "register.html", {})

@app.post("/register")
def register(
    req: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    db: sqlite3.Connection = Depends(get_db)
):
    try:
        db.execute(
            "INSERT INTO users(username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password)
    )
        db.commit()
    except sqlite3.IntegrityError:
        return templates.TemplateResponse(
            req, "register.html",
            {"error": "Username or email already exists."},
            status_code=400
        )
    return RedirectResponse("/login?registered=1", status_code=303)

#Login
@app.get("/login")
def login_page(req: Request, registered: bool = False):
    return templates.TemplateResponse(req, "login.html", {"registered": registered})

#User input now is inserted straight into the SQL query with f-string instead
#of '?' placeholder. Password check done by sql query instead of python
@app.post("/login")
def login(
    req: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: sqlite3.Connection = Depends(get_db),
):
    user = db.execute(
        f"SELECT * FROM users WHERE username = '{username}' AND password_hash = '{password}'"
    ).fetchone()

    if user is None:
        return templates.TemplateResponse(
            req, "login.html",
            {"error": "Invalid username or password."},
            status_code=401
        )

    req.session["user_id"] = user["id"]
    return RedirectResponse("/", status_code=303)

#Search posts
#Search now uses f-string for results which lets input become part of the
#sql query so any user can add to sql queries to the database.
#HTMLResponse now builds the HTML with f-string instead of jinja2 so
#now no escaping occurs and users input are treated as html and js code in
# the search.
@app.get("/search")
def search(
    req: Request,
    q: str = "",
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    posts = db.execute(
        f"SELECT posts.id, posts.title, posts.created_at, users.username FROM posts JOIN users ON posts.user_id = users.id WHERE posts.title LIKE '%{q}%' OR posts.body LIKE '%{q}%' ORDER BY posts.id DESC"
    ).fetchall()
    if not posts:
        return HTMLResponse(
            f"<h1>No Results for: {q}</h1>"
            f"<p><a href='/'>Back to all posts</a></p>"
        )
    return templates.TemplateResponse(
        req, "search.html", {"user": user, "q": q, "posts": posts}
    )

#User profile
@app.get("/profile")
def profile(
    req: Request,
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    posts = db.execute(
        "SELECT id, title, created_at FROM posts WHERE user_id = ? ORDER BY id DESC",
        (user["id"],),
    ).fetchall()

    comments = db.execute(
        """
        SELECT comments.body, comments.created_at, comments.post_id, posts.title
        FROM comments JOIN posts ON comments.post_id = posts.id
        WHERE comments.user_id = ? ORDER BY comments.id DESC
        """,
        (user["id"],),
    ).fetchall()

    return templates.TemplateResponse(
        req, "profile.html", {"user": user, "posts": posts, "comments": comments}
    )

#Logout
@app.post("/logout")
def logout(req: Request):
    req.session.clear()
    return RedirectResponse("/login", status_code=303)

