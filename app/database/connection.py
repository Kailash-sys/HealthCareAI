import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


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