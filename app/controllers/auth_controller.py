from flask import Blueprint, render_template, request, redirect, url_for, session, flash

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        usuario = request.form.get("usuario")
        password = request.form.get("password")

        # Temporal (después se validará contra PostgreSQL)
        if usuario == "admin" and password == "admin123":
            session["usuario"] = usuario
            return redirect(url_for("dashboard.dashboard"))

        flash("Usuario o contraseña incorrectos", "danger")

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))