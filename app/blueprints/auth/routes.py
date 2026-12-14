from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import login_user, logout_user
from appwrite.id import ID

from app.models.user_model import AuthenticatedUser, UserModel
from app.services.appwrite_service import appwrite

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "orang_tua")
        try:
            account_res = appwrite.users.create(
                user_id=ID.unique(), email=email, password=password, name=nama
            )
            UserModel.create_profile(
                account_res.id, nama, email, phone, role
            )
            flash("Registrasi berhasil! Silakan login.", "success")
            return redirect(url_for("auth.login"))
        except Exception as exc:
            flash(f"Gagal mendaftar: {exc}", "danger")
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
        except Exception as exc:
            flash(f"Login gagal: {exc}", "danger")
    return render_template("auth/login.html")


@auth_bp.get("/logout")
def logout():
    logout_user()
    session.clear()
    flash("Anda telah keluar.", "info")
    return redirect(url_for("auth.login"))
