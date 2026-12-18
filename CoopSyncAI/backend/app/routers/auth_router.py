"""Authentication, JWT token lifecycle, and profile routes."""

import random as _rnd

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.schemas import LoginRequest, RefreshTokenRequest, RegisterRequest
from auth.dependencies import get_current_user as auth_get_current_user
from auth.jwt_handler import create_access_token, create_refresh_token, decode_token
from auth.security import hash_password, verify_and_migrate_password
from database import User, get_db

router = APIRouter(tags=["Authentication"])


@router.post("/api/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    identifier = req.email_or_id.strip()
    user = db.query(User).filter(
        (User.email.ilike(identifier))
        | (User.student_id == identifier)
        | (User.name.ilike(identifier))
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Account not found. For students, please ensure your administrator has registered your Student ID.",
        )

    req_pass = req.password.strip() if req.password else ""
    is_valid, new_hash = verify_and_migrate_password(req_pass, user.password_hash)
    if not is_valid:
        raise HTTPException(status_code=401, detail="Incorrect password. Please verify your credentials.")

    if new_hash:
        user.password_hash = new_hash
        db.commit()

    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        student_id=user.student_id,
    )
    refresh_token = create_refresh_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "student_id": user.student_id,
            "roll_number": user.roll_number,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "department": user.department,
            "semester": user.semester,
            "degree": user.degree,
            "skills": user.skills,
            "avatar": user.avatar,
        },
    }


@router.post("/api/auth/refresh")
def refresh_token_endpoint(req: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        payload = decode_token(req.refresh_token.strip(), expected_type="refresh")
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid or expired refresh token: {exc}")

    user_id = payload.get("user_id")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User account no longer exists.")

    new_access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        student_id=user.student_id,
    )
    return {
        "access_token": new_access_token,
        "token_type": "bearer",
    }


@router.post("/api/auth/logout")
def logout(current_user: User = Depends(auth_get_current_user)):
    return {"success": True, "message": "Successfully logged out."}


@router.post("/api/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new admin or trainer account. Student accounts can only be created by an Admin."""
    if req.role == "student":
        raise HTTPException(
            status_code=403,
            detail="Student self-registration is disabled. Students must be registered by an Administrator in the Admin Portal.",
        )

    allowed_roles = {"admin", "trainer"}
    if req.role not in allowed_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role '{req.role}'. Allowed roles: {allowed_roles}")

    if db.query(User).filter(User.email.ilike(req.email.strip())).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    if req.student_id and db.query(User).filter(User.student_id == req.student_id.strip()).first():
        raise HTTPException(status_code=409, detail="A user with this Student ID already exists.")

    sid = req.student_id.strip() if req.student_id else None
    if not sid:
        if req.role == "student":
            sid = str(_rnd.randint(1000000, 9999999))
            while db.query(User).filter(User.student_id == sid).first():
                sid = str(_rnd.randint(1000000, 9999999))
        elif req.role == "admin":
            count = db.query(User).filter(User.role == "admin").count()
            sid = f"ADMIN{count + 1:03d}"
        elif req.role == "trainer":
            count = db.query(User).filter(User.role == "trainer").count()
            sid = f"TRN{count + 1:03d}"

    new_user = User(
        student_id=sid,
        roll_number=req.roll_number.strip() if req.roll_number else "",
        name=req.name.strip(),
        email=req.email.strip().lower(),
        password_hash=hash_password(req.password),
        role=req.role,
        department=req.department or "Computer Science & Engineering",
        semester=req.semester or "Sem 1",
        degree=req.degree or "B.Tech",
        gender=req.gender or "Male",
        skills=req.skills or "",
        avatar="https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "success": True,
        "message": f"Account created successfully for {new_user.name}.",
        "user": {
            "id": new_user.id,
            "student_id": new_user.student_id,
            "name": new_user.name,
            "email": new_user.email,
            "role": new_user.role,
            "department": new_user.department,
            "semester": new_user.semester,
            "degree": new_user.degree,
            "skills": new_user.skills,
            "avatar": new_user.avatar,
        },
    }


@router.get("/api/users/me")
def get_my_profile(current_user: User = Depends(auth_get_current_user)):
    return {
        "id": current_user.id,
        "student_id": current_user.student_id,
        "roll_number": current_user.roll_number,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
        "department": current_user.department,
        "semester": current_user.semester,
        "degree": current_user.degree,
        "skills": current_user.skills,
        "avatar": current_user.avatar,
    }
