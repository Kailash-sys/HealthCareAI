import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")


def get_supabase(access_token: str | None = None):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("Supabase credentials are missing")

    client = create_client(
        SUPABASE_URL,
        SUPABASE_KEY
    )

    if access_token:
        # Forward the user's JWT to PostgREST so Supabase RLS evaluates auth.uid()
        client.postgrest.auth(access_token)

    return client


def get_supabase_admin():
    """
    Service-role Supabase client for trusted backend background workers ONLY.
    Never expose SUPABASE_SERVICE_ROLE_KEY to the frontend.
    """
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for background scheduler jobs."
        )
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)