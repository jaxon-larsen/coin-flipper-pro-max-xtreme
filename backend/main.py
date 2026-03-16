from contextlib import asynccontextmanager
from typing import Optional
from datetime import datetime
from fastapi.responses import JSONResponse

from fastapi import FastAPI, Query, HTTPException, Cookie
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr

from database import create_database, get_conn
from User_Services import create_user, get_user, login_user
from Auth_Services import create_session, validate_session, delete_session, cleanup_expired_sessions, add_session_columns, get_user_from_session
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


from Auth_Services import get_user_from_session  # Add this import

@app.get("/api/flip")
def flip_coin(heads_chance: int = Query(50, ge=0, le=100), session_token: Optional[str] = Cookie(None)):
    # Get user from session if logged in
    username = None
    if session_token:
        user_id = get_user_from_session(session_token)
        if user_id:
            # You'll need a function to get username from user_id
            # For now, let's add a helper function
            conn = get_conn()
            cursor = conn.cursor()
            cursor.execute("SELECT username FROM users WHERE user_id = ?", (user_id,))
            result = cursor.fetchone()
            if result:
                username = result['username']
            conn.close()
    
    # Perform coin flip
    heads_probability = heads_chance / 100
    result = "Heads" if random.random() < heads_probability else "Tails"
    
    # Update flips if user is logged in
    if username:
        update_flips(username)
    
    return {"result": result, "username": username}


@app.post("/api/login")
def login(data: LoginRequest):
    print(f"Login attempt for username: {data.username}")  # Add logging
    
    user = login_user(data.username, data.password)
    print(f"Login result: {user}")  # Add logging
    
    # Check if the result is an error dictionary
    if user and isinstance(user, dict):
        if "error" in user:
            print(f"Login error: {user['error']}")
            raise HTTPException(status_code=401, detail=user["error"])
    
    if not user:
        print("No user found")
        raise HTTPException(status_code=401, detail="Invalid login")
    
    # Create session
    try:
        session_token = create_session(user["user_id"])
        print(f"Session created: {session_token}")
    except Exception as e:
        print(f"Session creation error: {e}")
        raise HTTPException(status_code=500, detail="Failed to create session")
    
    # Create response with user data
    response = JSONResponse(content={
        "message": "Login successful", 
        "user": {
            "user_id": user["user_id"],
            "username": user["username"],
            "email": user["email"]
        }
    })
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        max_age=86400,  # 24 hours in seconds
        expires=86400,
        samesite="lax",
        secure=False,  # Set to True in production
        path="/"
    )
    
    print("Login successful, returning response")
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
    
@app.post("/api/logout")
def logout(session_token: Optional[str] = Cookie(None)):
    if session_token:
        delete_session(session_token)
    
    response = JSONResponse(content={"message": "Logged out successfully"})
    response.delete_cookie("session_token", path="/")
    return response
