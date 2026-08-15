"""
Supabase database layer for the Voting System.
Every function returns simple Python dicts so the Flask routes stay easy to read.
Connection errors are retried automatically (fixes transient SSL/EOF errors).
"""

import os
import time
from datetime import datetime
from functools import wraps
import httpx
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

# Errors that are worth retrying (transient network / SSL issues)
RETRYABLE = (
    httpx.ConnectError,
    httpx.ReadError,
    httpx.ReadTimeout,
    httpx.RemoteProtocolError,
    httpx.ConnectTimeout,
)


def retry(f):
    """Retry a database call a few times on transient connection errors."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        for attempt in range(3):
            try:
                return f(*args, **kwargs)
            except RETRYABLE:
                if attempt == 2:
                    raise
                time.sleep(1 + attempt)
        return None

    return wrapper


@retry
def is_connected():
    """True if Supabase is reachable and the tables exist."""
    try:
        supabase.table("elections").select("id").limit(1).execute()
        return True
    except Exception:
        return False


@retry
def seed_data():
    """Insert demo data only if the tables are empty."""
    if not is_connected():
        return

    if supabase.table("admins").select("id", count="exact").execute().count == 0:
        supabase.table("admins").insert(
            {"username": "admin", "password": "admin123"}
        ).execute()

    if supabase.table("students").select("id", count="exact").execute().count == 0:
        supabase.table("students").insert(
            [
                {"student_id": "STU001", "name": "Alice Johnson", "password": "pass123", "course": "Computer Science", "year": 2},
                {"student_id": "STU002", "name": "Bob Smith", "password": "pass123", "course": "Business Admin", "year": 3},
                {"student_id": "STU003", "name": "Cara Lee", "password": "pass123", "course": "Engineering", "year": 1},
            ]
        ).execute()

    if supabase.table("candidates").select("id", count="exact").execute().count == 0:
        supabase.table("candidates").insert(
            [
                {"name": "David Kim", "position": "President", "party": "Blue Party", "motto": "Better days ahead"},
                {"name": "Eva Chen", "position": "President", "party": "Red Party", "motto": "For the students"},
                {"name": "Frank Diaz", "position": "Vice President", "party": "Blue Party", "motto": "Teamwork wins"},
                {"name": "Grace Tan", "position": "Treasurer", "party": "Green Party", "motto": "Honest money"},
            ]
        ).execute()

    if supabase.table("elections").select("id", count="exact").execute().count == 0:
        supabase.table("elections").insert(
            {"title": "Student Council 2026", "description": "Vote for your new student council members.", "is_open": True}
        ).execute()


# ------------------------------------------------------------------
# Auth
# ------------------------------------------------------------------
@retry
def get_admin(username, password):
    rows = supabase.table("admins").select("*").eq("username", username).eq("password", password).limit(1).execute()
    return rows.data[0] if rows.data else None


@retry
def get_student_by_login(student_id, password):
    rows = supabase.table("students").select("*").eq("student_id", student_id).eq("password", password).limit(1).execute()
    return rows.data[0] if rows.data else None


@retry
def get_student(student_id):
    rows = supabase.table("students").select("*").eq("id", student_id).limit(1).execute()
    return rows.data[0] if rows.data else None


# ------------------------------------------------------------------
# Students CRUD
# ------------------------------------------------------------------
@retry
def list_students():
    return supabase.table("students").select("*").order("student_id").execute().data


@retry
def add_student(student_id, name, password, course, year):
    supabase.table("students").insert(
        {"student_id": student_id, "name": name, "password": password, "course": course, "year": year}
    ).execute()


@retry
def update_student(student_id, name, password, course, year):
    supabase.table("students").update(
        {"name": name, "password": password, "course": course, "year": year}
    ).eq("id", student_id).execute()


@retry
def delete_student(student_id):
    supabase.table("votes").delete().eq("student_id", student_id).execute()
    supabase.table("students").delete().eq("id", student_id).execute()


# ------------------------------------------------------------------
# Candidates CRUD
# ------------------------------------------------------------------
@retry
def list_candidates():
    return supabase.table("candidates").select("*").order("position").execute().data


@retry
def get_candidate(candidate_id):
    rows = supabase.table("candidates").select("*").eq("id", candidate_id).limit(1).execute()
    return rows.data[0] if rows.data else None


@retry
def add_candidate(name, position, party, motto, photo):
    supabase.table("candidates").insert(
        {"name": name, "position": position, "party": party, "motto": motto, "photo": photo}
    ).execute()


@retry
def update_candidate(candidate_id, name, position, party, motto, photo):
    supabase.table("candidates").update(
        {"name": name, "position": position, "party": party, "motto": motto, "photo": photo}
    ).eq("id", candidate_id).execute()


@retry
def delete_candidate(candidate_id):
    supabase.table("votes").delete().eq("candidate_id", candidate_id).execute()
    supabase.table("candidates").delete().eq("id", candidate_id).execute()


# ------------------------------------------------------------------
# Elections
# ------------------------------------------------------------------
@retry
def list_elections():
    return supabase.table("elections").select("*").order("id", desc=True).execute().data


@retry
def get_election(election_id):
    rows = supabase.table("elections").select("*").eq("id", election_id).limit(1).execute()
    return rows.data[0] if rows.data else None


@retry
def add_election(title, description):
    supabase.table("elections").insert(
        {"title": title, "description": description, "is_open": False}
    ).execute()


@retry
def update_election(election_id, title, description):
    supabase.table("elections").update(
        {"title": title, "description": description}
    ).eq("id", election_id).execute()


@retry
def delete_election(election_id):
    supabase.table("votes").delete().eq("election_id", election_id).execute()
    supabase.table("elections").delete().eq("id", election_id).execute()


@retry
def toggle_election(election_id):
    election = get_election(election_id)
    if election:
        supabase.table("elections").update(
            {"is_open": not election["is_open"]}
        ).eq("id", election_id).execute()
        return "opened" if not election["is_open"] else "closed"
    return None


# ------------------------------------------------------------------
# Votes
# ------------------------------------------------------------------
@retry
def get_vote(election_id, student_id):
    rows = supabase.table("votes").select("*").eq("election_id", election_id).eq("student_id", student_id).limit(1).execute()
    return rows.data[0] if rows.data else None


@retry
def add_vote(election_id, student_id, candidate_id):
    supabase.table("votes").insert(
        {
            "election_id": election_id,
            "student_id": student_id,
            "candidate_id": candidate_id,
            "voted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    ).execute()


# ------------------------------------------------------------------
# Stats & results
# ------------------------------------------------------------------
@retry
def count_rows(table_name):
    return supabase.table(table_name).select("id", count="exact").execute().count


@retry
def results_for_election(election_id):
    """Return [{"name":..., "position":..., "party":..., "votes": n}, ...] sorted by votes desc."""
    candidates = supabase.table("candidates").select("*").execute().data
    votes = supabase.table("votes").select("*").eq("election_id", election_id).execute().data

    counts = {}
    for vote in votes:
        candidate_id = vote["candidate_id"]
        counts[candidate_id] = counts.get(candidate_id, 0) + 1

    rows = [
        {"name": c["name"], "position": c["position"], "party": c["party"], "votes": counts.get(c["id"], 0)}
        for c in candidates
    ]
    rows.sort(key=lambda r: r["votes"], reverse=True)
    return rows
