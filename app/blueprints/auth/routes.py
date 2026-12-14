import logging

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import login_user, logout_user
from appwrite.id import ID

from app.models.user_model import AuthenticatedUser, UserModel
from app.services.appwrite_service import appwrite

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

logger = logging.getLogger(__name__)
ALLOWED_ROLES = {"orang_tua"}


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "orang_tua").strip()
        if not nama or not email or not password:
            flash("Nama, email, dan password wajib diisi.", "danger")
            return render_template("auth/register.html")
        if role not in ALLOWED_ROLES:
            flash("Peran pengguna tidak valid.", "danger")
            return render_template("auth/register.html")

        account_id = None
        try:
            account_res = appwrite.users.create(
                user_id=ID.unique(), email=email, password=password, name=nama
            )
            account_id = account_res.id
            UserModel.create_profile(account_id, nama, email, phone, role)
            flash("Registrasi berhasil! Silakan login.", "success")
            return redirect(url_for("auth.login"))
        except Exception:
            logger.exception("Registrasi gagal untuk email %s", email)
            if account_id:
                try:
                    appwrite.users.delete(account_id)
                except Exception:
                    logger.exception("Gagal membersihkan akun %s", account_id)
            flash("Gagal mendaftar. Periksa data Anda atau coba lagi nanti.", "danger")
    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "")
            account = appwrite.account.create_email_password_session(email, password)
            user_id = account.userid
            profile = UserModel.get_by_id(user_id)
            profile_data = profile.data if profile else {}
            user_name = (
                profile_data.get("nama_orang_tua", email)
                if isinstance(profile_data, dict)
                else email
            )
            user_role = (
                profile_data.get("role", "orang_tua")
                if isinstance(profile_data, dict)
                else "orang_tua"
            )
            session.clear()
            login_user(AuthenticatedUser(user_id, user_name, user_role))
            flash("Berhasil masuk!", "success")
            return redirect(url_for("dashboard.index"))
        except Exception:
            logger.exception("Login gagal untuk email %s", request.form.get("email", ""))
            flash("Email atau password salah.", "danger")
    return render_template("auth/login.html")


@auth_bp.post("/logout")
def logout():
    logout_user()
    session.clear()
    flash("Anda telah keluar.", "info")
    return redirect(url_for("auth.login"))
