from fastapi import FastAPI, Depends, Form, Request, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from .database import initialize_db, get_db
import sqlite3, hashlib, hmac, os
import logging

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="aero") #Session cookie for login
templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
initialize_db()

#Logging security events to security.log in root directory
logging.basicConfig(
    filename="security.log", level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
security_log = logging.getLogger("security")

#Hash method with PBKDF2 sha256 and random salt
def hash_password(password:str) -> str:
    salt = os.urandom(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
    return salt.hex() + "$" + hashed.hex()

def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, hash_hex = stored.split("$")
    except ValueError:
        return False
    salt = bytes.fromhex(salt_hex)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
    return hmac.compare_digest(hashed.hex(), hash_hex)


#Login access check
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
    req: Request,
    title: str = Form(...),
    body: str = Form(...),
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    if len(title) > 100 or len(body) > 1500:
        security_log.warning(
            "Potential post spam from user '%s' at '%s'",
            user["username"], req.client.host
        )
        return HTMLResponse(
            "<p>Post title must be under 100 characters and body must be under 1500 characters</p>"
            "<a href='/'>Back</a>",
            status_code=400
        )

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
    req: Request,
    post_id: int,
    body: str = Form(...),
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    if len(body) > 500:
        security_log.warning(
            "Potential comment spam from user '%s' at '%s'", 
            user["username"], req.client.host
        )
        return HTMLResponse(
            "<p>Comment must be under 500 characters</p>"
            "<a href='/'>Back</a>",
            status_code=400
        )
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
    if len(password) < 8:
        return templates.TemplateResponse(
            req, "register.html",
            {"error": "Password must be 8 characters minimum"},
            status_code=400
        )
    try:
        db.execute(
            "INSERT INTO users(username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, hash_password(password))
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

@app.post("/login")
def login(
    req: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: sqlite3.Connection = Depends(get_db),
):
    user = db.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()

    if user is None or not verify_password(password, user["password_hash"]):
        security_log.warning(
            "User '%s' failed to login from '%s'", username, req.client.host
        )
        return templates.TemplateResponse(
            req, "login.html",
            {"error": "Invalid username or password."},
            status_code=401
        )
    
    security_log.info(
        "User '%s' succesfully logged in from '%s'", username, req.client.host
    )
    req.session["user_id"] = user["id"]
    return RedirectResponse("/", status_code=303)

#Search posts
@app.get("/search")
def search(
    req: Request,
    q: str = "",
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    posts = db.execute(
        """
        SELECT posts.id, posts.title, posts.created_at, users.username
        FROM posts JOIN users ON posts.user_id = users.id
        WHERE posts.title LIKE ? OR posts.body LIKE ?
        ORDER BY posts.id DESC
        """,(f"%{q}%", f"%{q}%"),
    ).fetchall()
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

#User API
@app.get("/api/users/{user_id}")
def get_user_api(
    user_id: int,
    user=Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    row = db.execute(
        "SELECT id, username FROM users WHERE id = ?", (user_id,)
    ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="User not found")

    return {"id": row["id"], "username": row["username"]}

#Logout
@app.post("/logout")
def logout(req: Request):
    req.session.clear()
    return RedirectResponse("/login", status_code=303)

