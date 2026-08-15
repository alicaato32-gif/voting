"""
Voting System - Flask CRUD App
Admin + Student roles, Supabase (PostgreSQL) database, Tailwind CSS frontend.
"""

import os
from datetime import datetime
from functools import wraps
import httpx
from flask import Flask, render_template, request, redirect, url_for, session, flash
from postgrest.exceptions import APIError
from werkzeug.utils import secure_filename

import db

app = Flask(__name__)
app.secret_key = "voting-system-secret-key"

# Photo upload settings
UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max

# Check Supabase connection + seed demo data on startup
SUPABASE_READY = db.is_connected()
if SUPABASE_READY:
    try:
        db.seed_data()
    except Exception as e:
        print("Seed error:", e)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_photo(photo_file):
    """Save an uploaded photo and return its filename, or None if no file."""
    if not photo_file or photo_file.filename == "":
        return None
    if not allowed_file(photo_file.filename):
        flash("Photo must be a png, jpg, jpeg, gif or webp file.", "danger")
        return None
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    filename = secure_filename(photo_file.filename)
    unique_name = datetime.now().strftime("%Y%m%d%H%M%S") + "_" + filename
    photo_file.save(os.path.join(UPLOAD_FOLDER, unique_name))
    return unique_name


# ------------------------------------------------------------------
# Friendly error handling for Supabase problems
# ------------------------------------------------------------------
@app.errorhandler(APIError)
def handle_supabase_error(e):
    flash(f"Supabase error: {e.message}", "danger")
    return redirect(request.referrer or url_for("home"))


@app.errorhandler(httpx.ConnectError)
@app.errorhandler(httpx.RemoteProtocolError)
@app.errorhandler(httpx.ReadError)
def handle_connection_error(e):
    flash("Connection to Supabase failed. Check your internet connection and try again.", "danger")
    return redirect(request.referrer or url_for("home"))


@app.context_processor
def inject_supabase_status():
    return {"supabase_ready": SUPABASE_READY}


# ------------------------------------------------------------------
# Login helpers
# ------------------------------------------------------------------
def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Please login as admin first.", "warning")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)

    return wrapper


def student_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("role") != "student":
            flash("Please login as student first.", "warning")
            return redirect(url_for("student_login"))
        return f(*args, **kwargs)

    return wrapper


def get_current_student():
    return db.get_student(session.get("user_id"))


# ------------------------------------------------------------------
# Home page
# ------------------------------------------------------------------
@app.route("/")
def home():
    return render_template("index.html")


# ------------------------------------------------------------------
# Admin: login / logout
# ------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        admin = db.get_admin(username, password)

        if admin:
            session.clear()
            session["role"] = "admin"
            session["user_id"] = admin["id"]
            flash("Welcome back, Admin!", "success")
            return redirect(url_for("admin_dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("admin_login"))


# ------------------------------------------------------------------
# Admin: dashboard
# ------------------------------------------------------------------
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    total_students = db.count_rows("students")
    total_candidates = db.count_rows("candidates")
    total_elections = db.count_rows("elections")
    total_votes = db.count_rows("votes")
    recent_elections = db.list_elections()[:5]

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_candidates=total_candidates,
        total_elections=total_elections,
        total_votes=total_votes,
        recent_elections=recent_elections,
    )


# ------------------------------------------------------------------
# Admin: manage students (CRUD)
# ------------------------------------------------------------------
@app.route("/admin/students")
@admin_required
def students_list():
    students = db.list_students()
    return render_template("admin/students.html", students=students)


@app.route("/admin/students/add", methods=["GET", "POST"])
@admin_required
def students_add():
    if request.method == "POST":
        student_id = request.form.get("student_id").strip()
        name = request.form.get("name").strip()
        password = request.form.get("password")
        course = request.form.get("course")
        year = request.form.get("year") or None

        try:
            db.add_student(student_id, name, password, course, year)
            flash("Student added successfully!", "success")
        except APIError:
            flash("Student ID already exists. Please use another ID.", "danger")

        return redirect(url_for("students_list"))

    return render_template("admin/student_form.html", student=None)


@app.route("/admin/students/edit/<int:student_id>", methods=["GET", "POST"])
@admin_required
def students_edit(student_id):
    if request.method == "POST":
        name = request.form.get("name").strip()
        password = request.form.get("password")
        course = request.form.get("course")
        year = request.form.get("year") or None

        db.update_student(student_id, name, password, course, year)
        flash("Student updated successfully!", "success")
        return redirect(url_for("students_list"))

    student = db.get_student(student_id)
    return render_template("admin/student_form.html", student=student)


@app.route("/admin/students/delete/<int:student_id>")
@admin_required
def students_delete(student_id):
    db.delete_student(student_id)
    flash("Student deleted.", "info")
    return redirect(url_for("students_list"))


# ------------------------------------------------------------------
# Admin: manage candidates (CRUD)
# ------------------------------------------------------------------
@app.route("/admin/candidates")
@admin_required
def candidates_list():
    candidates = db.list_candidates()
    return render_template("admin/candidates.html", candidates=candidates)


@app.route("/admin/candidates/add", methods=["GET", "POST"])
@admin_required
def candidates_add():
    if request.method == "POST":
        name = request.form.get("name").strip()
        position = request.form.get("position").strip()
        party = request.form.get("party")
        motto = request.form.get("motto")
        photo = save_photo(request.files.get("photo"))

        db.add_candidate(name, position, party, motto, photo)
        flash("Candidate added successfully!", "success")
        return redirect(url_for("candidates_list"))

    return render_template("admin/candidate_form.html", candidate=None)


@app.route("/admin/candidates/edit/<int:candidate_id>", methods=["GET", "POST"])
@admin_required
def candidates_edit(candidate_id):
    if request.method == "POST":
        name = request.form.get("name").strip()
        position = request.form.get("position").strip()
        party = request.form.get("party")
        motto = request.form.get("motto")

        # Keep old photo unless a new one is uploaded
        photo = None
        photo_file = request.files.get("photo")
        if photo_file and photo_file.filename:
            photo = save_photo(photo_file)
        if not photo:
            old = db.get_candidate(candidate_id)
            photo = old["photo"] if old else None

        db.update_candidate(candidate_id, name, position, party, motto, photo)
        flash("Candidate updated successfully!", "success")
        return redirect(url_for("candidates_list"))

    candidate = db.get_candidate(candidate_id)
    return render_template("admin/candidate_form.html", candidate=candidate)


@app.route("/admin/candidates/delete/<int:candidate_id>")
@admin_required
def candidates_delete(candidate_id):
    # Remove photo file from disk
    candidate = db.get_candidate(candidate_id)
    if candidate and candidate.get("photo"):
        photo_path = os.path.join(UPLOAD_FOLDER, candidate["photo"])
        if os.path.exists(photo_path):
            os.remove(photo_path)

    db.delete_candidate(candidate_id)
    flash("Candidate deleted.", "info")
    return redirect(url_for("candidates_list"))


# ------------------------------------------------------------------
# Admin: manage elections
# ------------------------------------------------------------------
@app.route("/admin/elections")
@admin_required
def elections_list():
    elections = db.list_elections()
    return render_template("admin/elections.html", elections=elections)


@app.route("/admin/elections/add", methods=["GET", "POST"])
@admin_required
def elections_add():
    if request.method == "POST":
        title = request.form.get("title").strip()
        description = request.form.get("description")

        db.add_election(title, description)
        flash("Election created! Open it to start voting.", "success")
        return redirect(url_for("elections_list"))

    return render_template("admin/election_form.html", election=None)


@app.route("/admin/elections/edit/<int:election_id>", methods=["GET", "POST"])
@admin_required
def elections_edit(election_id):
    if request.method == "POST":
        title = request.form.get("title").strip()
        description = request.form.get("description")

        db.update_election(election_id, title, description)
        flash("Election updated successfully!", "success")
        return redirect(url_for("elections_list"))

    election = db.get_election(election_id)
    return render_template("admin/election_form.html", election=election)


@app.route("/admin/elections/delete/<int:election_id>")
@admin_required
def elections_delete(election_id):
    db.delete_election(election_id)
    flash("Election deleted.", "info")
    return redirect(url_for("elections_list"))


@app.route("/admin/elections/toggle/<int:election_id>")
@admin_required
def elections_toggle(election_id):
    action = db.toggle_election(election_id)
    if action:
        flash(f"Election {action}!", "success")
    return redirect(url_for("elections_list"))


# ------------------------------------------------------------------
# Admin: view results
# ------------------------------------------------------------------
@app.route("/admin/results")
@admin_required
def admin_results():
    elections = db.list_elections()

    results_by_election = {}
    for election in elections:
        rows = db.results_for_election(election["id"])
        results_by_election[election["id"]] = rows
        election["total_votes"] = sum(row["votes"] for row in rows)

    return render_template(
        "admin/results.html",
        elections=elections,
        results_by_election=results_by_election,
    )


# ------------------------------------------------------------------
# Student: login / logout
# ------------------------------------------------------------------
@app.route("/student/login", methods=["GET", "POST"])
def student_login():
    if request.method == "POST":
        student_id = request.form.get("student_id").strip()
        password = request.form.get("password")

        student = db.get_student_by_login(student_id, password)

        if student:
            session.clear()
            session["role"] = "student"
            session["user_id"] = student["id"]
            flash(f"Welcome, {student['name']}!", "success")
            return redirect(url_for("student_dashboard"))

        flash("Invalid Student ID or password.", "danger")

    return render_template("student/login.html")


@app.route("/student/logout")
def student_logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("student_login"))


# ------------------------------------------------------------------
# Student: dashboard (view elections + voting status)
# ------------------------------------------------------------------
@app.route("/student/dashboard")
@student_required
def student_dashboard():
    student = get_current_student()
    elections = db.list_elections()

    elections_status = []
    for election in elections:
        voted = db.get_vote(election["id"], student["id"])
        elections_status.append({"election": election, "voted": voted is not None})

    return render_template(
        "student/dashboard.html", student=student, elections_status=elections_status
    )


# ------------------------------------------------------------------
# Student: view election + candidates, vote
# ------------------------------------------------------------------
@app.route("/student/election/<int:election_id>")
@student_required
def student_election(election_id):
    student = get_current_student()

    election = db.get_election(election_id)
    if not election:
        flash("Election not found.", "danger")
        return redirect(url_for("student_dashboard"))

    candidates = db.list_candidates()

    already_voted = db.get_vote(election_id, student["id"])

    my_vote = None
    if already_voted:
        my_vote = db.get_candidate(already_voted["candidate_id"])

    return render_template(
        "student/election.html",
        student=student,
        election=election,
        candidates=candidates,
        already_voted=already_voted,
        my_vote=my_vote,
    )


@app.route("/student/vote/<int:election_id>", methods=["POST"])
@student_required
def student_vote(election_id):
    student = get_current_student()
    candidate_id = request.form.get("candidate_id")

    election = db.get_election(election_id)
    if not election:
        flash("Election not found.", "danger")
        return redirect(url_for("student_dashboard"))

    if not election["is_open"]:
        flash("This election is closed. Voting is not allowed.", "danger")
        return redirect(url_for("student_election", election_id=election_id))

    # Prevent duplicate voting
    already_voted = db.get_vote(election_id, student["id"])
    if already_voted:
        flash("You have already voted in this election!", "danger")
        return redirect(url_for("student_election", election_id=election_id))

    if not candidate_id:
        flash("Please select a candidate.", "danger")
        return redirect(url_for("student_election", election_id=election_id))

    db.add_vote(election_id, student["id"], candidate_id)

    flash("Your vote has been cast successfully! Thank you for voting.", "success")
    return redirect(url_for("student_election", election_id=election_id))


# ------------------------------------------------------------------
# Student: view results
# ------------------------------------------------------------------
@app.route("/student/results")
@student_required
def student_results():
    elections = db.list_elections()

    results_by_election = {}
    for election in elections:
        results_by_election[election["id"]] = db.results_for_election(election["id"])

    return render_template(
        "student/results.html",
        student=get_current_student(),
        elections=elections,
        results_by_election=results_by_election,
    )


# ------------------------------------------------------------------
# Run the app
# ------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True)
