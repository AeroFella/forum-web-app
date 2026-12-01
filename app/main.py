from fastapi import FastAPI, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from .database import initialize_db, get_db
import sqlite3

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="aero") #Cookies
templates = Jinja2Templates(directory="app/templates")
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

@app.get("/")
def home(req: Request, user=Depends(get_current_user)):
    return templates.TemplateResponse(req, "home.html", {"user": user})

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

    if user is None or user["password_hash"] != password:
        return templates.TemplateResponse(
            req, "login.html",
            {"error": "Invalid username or password."},
            status_code=401
        )

    req.session["user_id"] = user["id"]
    return RedirectResponse("/", status_code=303)

@app.post("/logout")
def logout(req: Request):
    req.session.clear()
    return RedirectResponse("/login", status_code=303)