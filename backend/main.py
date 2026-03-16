from contextlib import asynccontextmanager
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr

from database import create_database
from User_Services import create_user, get_user, login_user
from Auth_Services import create_session, validate_session, delete_session, cleanup_expired_sessions, add_session_columns
from Game_Services import update_flips

import random

class LoginRequest(BaseModel):
    username:str
    password:str

class SignupRequests(BaseModel):
    username:str
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    user_id: int
    username: str
    email: str
    created_at: Optional[str] = None

@asynccontextmanager
async def lifespan(_: FastAPI):
    create_database()
    add_session_columns()
    cleanup_expired_sessions()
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
    update_flips()
    return {"result": result}

@app.post("/api/login")
def login(data: LoginRequest):
    user = login_user(data.username, data.password)
    
    # Check if the result is an error
    if isinstance(user, dict) and "error" in user:
        raise HTTPException(status_code=401, detail=user["error"])
    
    if not user:
        raise HTTPException(status_code=401, detail="Invalid login")
    
    # Create session
    session_token = create_session(user["user_id"])
    
    response = JSONResponse(content={
        "message": "Login successful", 
        "user": {
            "user_id": user["user_id"],
            "username": user["username"],
            "email": user["email"]
        }
    })
    
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        max_age=86400,
        expires=86400,
        samesite="lax",
        secure=False,
        path="/"
    )
    
    return response

@app.post("/api/signup")
def signup(data: SignupRequests):

    try:
        user_id = create_user(
            username= data.username, 
            password=data.password, 
            email= data.email
        )

        return {"message": "User created successfully", "user_id": user_id}
    
    except Exception as e:
        #so user knows account is already made with credentials
        if "UNIQUE constraint failed" in str(e):
            raise HTTPException(
                status_code=400,
                detail="Username or email already exist"
            )
        raise HTTPException(status_code=500, detail=str(e))
    

