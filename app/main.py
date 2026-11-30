from fastapi import FastAPI
from .database import initialize_db

app = FastAPI()
initialize_db()

@app.get("/")
def home():
    return {"message": "Hello forum"}