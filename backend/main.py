from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.database import create_database
import random


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/flip")
def flip_coin():
    return {"result": random.choice(["heads", "tails"])}
