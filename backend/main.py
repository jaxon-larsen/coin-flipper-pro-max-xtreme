from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from backend.database import create_database
import random


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_database()
    yield


app = FastAPI(lifespan=lifespan)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/flip")
def flip_coin(heads_chance: int = Query(50, ge=0, le=100)):
    heads_probability = heads_chance / 100
    result = "Heads" if random.random() < heads_probability else "Tails"
    return {"result": result}
