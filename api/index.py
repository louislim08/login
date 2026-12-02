"""
Template Flask Login -> Dashboard
Deploy: Vercel | Database: Supabase (PostgreSQL)
"""
import os
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.pool import NullPool
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ganti-secret-key-ini")

# DATABASE_URL diambil dari Environment Variable (Vercel / file .env lokal).
# Gunakan connection string "Transaction pooler" Supabase (port 6543).
db_url = os.environ.get("DATABASE_URL", "sqlite:///local.db")
# Paksa pakai driver psycopg (versi 3) supaya cocok dengan requirements.txt
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+psycopg://", 1)
elif db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
# NullPool: tidak menahan koneksi, cocok untuk serverless (Vercel)
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"poolclass": NullPool}

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    nama = db.Column(db.String(100))
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def index():
    return redirect(url_for("dashboard" if "user_id" in session else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear()
            session["user_id"] = user.id
            session["nama"] = user.nama or user.username
            return redirect(url_for("dashboard"))

        flash("Username atau password salah.", "danger")
    return render_template("login.html")


WIB = timezone(timedelta(hours=7))


def _to_wib(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(WIB)


@app.route("/dashboard")
@login_required
def dashboard():
    sekarang_wib = datetime.now(WIB)
    awal_hari_ini_wib = sekarang_wib.replace(hour=0, minute=0, second=0, microsecond=0)
    tujuh_hari_lalu_wib = sekarang_wib - timedelta(days=7)

    total_user = User.query.count()
    user_hari_ini = User.query.filter(
        User.created_at >= awal_hari_ini_wib.astimezone(timezone.utc)
    ).count()
    user_7_hari = User.query.filter(
        User.created_at >= tujuh_hari_lalu_wib.astimezone(timezone.utc)
    ).count()

    hari_list = [awal_hari_ini_wib - timedelta(days=i) for i in range(6, -1, -1)]
    users_rentang = User.query.filter(
        User.created_at >= hari_list[0].astimezone(timezone.utc)
    ).all()
    counts_per_day = {d.date(): 0 for d in hari_list}
    for u in users_rentang:
        wib_dt = _to_wib(u.created_at)
        if wib_dt:
            tgl = wib_dt.date()
            if tgl in counts_per_day:
                counts_per_day[tgl] += 1

    bulan_singkat = [
        "", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
        "Jul", "Agu", "Sep", "Okt", "Nov", "Des"
    ]
    chart_labels = [f"{d.day} {bulan_singkat[d.month]}" for d in hari_list]
    chart_values = [counts_per_day[d.date()] for d in hari_list]

    user_lama = max(total_user - user_7_hari, 0)
    komposisi_labels = ["User Baru (7 Hari)", "User Lama"]
    komposisi_values = [user_7_hari, user_lama]

    user_terbaru_query = User.query.order_by(User.created_at.desc(), User.id.desc()).limit(5).all()
    user_terbaru = []
    for u in user_terbaru_query:
        tampil_nama = u.nama or u.username
        inisial = tampil_nama[:1].upper() if tampil_nama else "?"
        wib_dt = _to_wib(u.created_at)
        tanggal = (
            f"{wib_dt.day} {bulan_singkat[wib_dt.month]} {wib_dt.year}"
            if wib_dt
            else "-"
        )
        user_terbaru.append({
            "nama": tampil_nama,
            "inisial": inisial,
            "username": u.username,
            "tanggal": tanggal,
        })

    nama_hari = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
    nama_bulan = [
        "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember"
    ]
    tanggal_hari_ini = (
        f"{nama_hari[sekarang_wib.weekday()]}, "
        f"{sekarang_wib.day} {nama_bulan[sekarang_wib.month]} {sekarang_wib.year}"
    )

    return render_template(
        "dashboard.html",
        nama=session["nama"],
        tanggal_hari_ini=tanggal_hari_ini,
        total_user=total_user,
        user_hari_ini=user_hari_ini,
        user_7_hari=user_7_hari,
        chart_labels=chart_labels,
        chart_values=chart_values,
        komposisi_labels=komposisi_labels,
        komposisi_values=komposisi_values,
        user_terbaru=user_terbaru,
    )


@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah logout.", "success")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
