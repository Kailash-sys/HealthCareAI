from fastapi import APIRouter, HTTPException
from app.database.connection import get_supabase
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# REGISTER
@router.post("/register")
def register(data: RegisterRequest):

    try:
        supabase = get_supabase()

        response = supabase.auth.sign_up({
            "email": data.email,
            "password": data.password
        })

        user = response.user
        session = response.session

        if not user:
            raise HTTPException(
                status_code=400,
                detail="Registration failed"
            )

        return {
            "message": (
                "Registration successful. "
                "Please verify your email if required."
            ),
            "user_id": user.id,
            "access_token": (
                session.access_token if session else None
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Unable to register. Check your details."
        )


# LOGIN
@router.post("/login")
def login(data: LoginRequest):

    try:
        supabase = get_supabase()

        response = supabase.auth.sign_in_with_password({
            "email": data.email,
            "password": data.password
        })

        return {
            "message": "Login successful",
            "user_id": response.user.id,
            "access_token": response.session.access_token
        }

    except Exception as e:

        print("ERROR TYPE:", type(e).__name__)
        print("ERROR MESSAGE:", str(e))
        print("ERROR CODE:", getattr(e, "code", None))
        print("ERROR STATUS:", getattr(e, "status", None))

        raise HTTPException(
            status_code=401,
            detail="Login failed. Check backend terminal."
        )