from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.repositories.auth_repository import (
    aprobar_cuenta,
    buscar_cuenta_por_id,
    buscar_cuenta_por_usuario,
    crear_cuenta,
    existe_usuario,
    listar_cuentas_pendientes,
    rechazar_cuenta,
)

auth_bp = Blueprint("auth", __name__)


def solo_administrador(funcion):
    @wraps(funcion)
    def envoltura(*args, **kwargs):
        if not session.get("usuario_id"):
            flash("Debes iniciar sesión para continuar.", "warning")
            return redirect(url_for("auth.login"))

        if session.get("rol") != "Administrador":
            flash("No tienes permisos para acceder a esta sección.", "danger")
            return redirect(url_for("reportes.dashboard"))

        return funcion(*args, **kwargs)

    return envoltura


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("usuario_id"):
        return redirect(url_for("reportes.dashboard"))

    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        password = request.form.get("password", "")

        if not usuario or not password:
            flash("Ingresa tu usuario y contraseña.", "warning")
            return render_template("login.html", usuario=usuario)

        cuenta = buscar_cuenta_por_usuario(usuario)

        if cuenta is None:
            flash("Usuario o contraseña incorrectos.", "danger")
            return render_template("login.html", usuario=usuario)

        if not cuenta["activo"]:
            flash(
                "Tu cuenta todavía no ha sido activada. Contacta al administrador de la biblioteca.",
                "warning",
            )
            return render_template("login.html", usuario=usuario)

        if not check_password_hash(cuenta["password_hash"], password):
            flash("Usuario o contraseña incorrectos.", "danger")
            return render_template("login.html", usuario=usuario)

        session.clear()
        session["usuario_id"] = cuenta["id"]
        session["nombre"] = cuenta["nombre"]
        session["usuario"] = cuenta["usuario"]
        session["rol"] = cuenta["rol"]

        flash(f"Bienvenido, {cuenta['nombre']}.", "success")
        return redirect(url_for("reportes.dashboard"))

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("usuario_id"):
        return redirect(url_for("reportes.dashboard"))

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        usuario = request.form.get("usuario", "").strip().lower()
        password = request.form.get("password", "")
        confirmar_password = request.form.get("confirmar_password", "")

        if not nombre:
            flash("Ingresa tu nombre completo.", "warning")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if len(nombre) < 5:
            flash("El nombre completo debe tener al menos 5 caracteres.", "warning")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if not usuario:
            flash("Ingresa un nombre de usuario.", "warning")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if len(usuario) < 4:
            flash("El usuario debe tener al menos 4 caracteres.", "warning")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if " " in usuario:
            flash("El nombre de usuario no puede contener espacios.", "warning")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if len(password) < 8:
            flash("La contraseña debe tener al menos 8 caracteres.", "warning")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if password != confirmar_password:
            flash("Las contraseñas no coinciden.", "danger")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        if existe_usuario(usuario):
            flash(f"El usuario '{usuario}' ya está registrado.", "danger")
            return render_template("register.html", nombre=nombre, usuario=usuario)

        try:
            crear_cuenta(
                nombre=nombre,
                usuario=usuario,
                password_hash=generate_password_hash(password),
                rol="Consulta",
                activo=False,
            )
            flash(
                "Tu cuenta fue creada correctamente. Un administrador debe activarla antes de que puedas iniciar sesión.",
                "success",
            )
            return redirect(url_for("auth.login"))
        except Exception as error:
            print(f"Error al registrar la cuenta: {error}")
            flash("No se pudo crear la cuenta. Inténtalo nuevamente.", "danger")
            return render_template("register.html", nombre=nombre, usuario=usuario)

    return render_template("register.html")


@auth_bp.route("/admin/cuentas/pendientes", methods=["GET"])
@solo_administrador
def cuentas_pendientes():
    return render_template(
        "cuentas_pendientes.html",
        cuentas=listar_cuentas_pendientes(),
    )


@auth_bp.route("/admin/cuentas/<int:cuenta_id>/aprobar", methods=["POST"])
@solo_administrador
def aprobar_cuenta_pendiente(cuenta_id):
    cuenta = buscar_cuenta_por_id(cuenta_id)

    if cuenta is None:
        flash("La cuenta solicitada no existe.", "danger")
        return redirect(url_for("auth.cuentas_pendientes"))

    if cuenta["activo"]:
        flash("La cuenta ya se encuentra activa.", "warning")
        return redirect(url_for("auth.cuentas_pendientes"))

    rol = request.form.get("rol", "Consulta").strip()
    roles_permitidos = {"Administrador", "Bibliotecario", "Consulta"}

    if rol not in roles_permitidos:
        flash("El rol seleccionado no es válido.", "danger")
        return redirect(url_for("auth.cuentas_pendientes"))

    if aprobar_cuenta(cuenta_id, rol):
        flash(
            f"La cuenta de {cuenta['nombre']} fue aprobada con el rol {rol}.",
            "success",
        )
    else:
        flash("No se pudo aprobar la cuenta.", "danger")

    return redirect(url_for("auth.cuentas_pendientes"))


@auth_bp.route("/admin/cuentas/<int:cuenta_id>/rechazar", methods=["POST"])
@solo_administrador
def rechazar_cuenta_pendiente(cuenta_id):
    cuenta = buscar_cuenta_por_id(cuenta_id)

    if cuenta is None:
        flash("La cuenta solicitada no existe.", "danger")
        return redirect(url_for("auth.cuentas_pendientes"))

    if cuenta["activo"]:
        flash("No se puede rechazar una cuenta activa.", "danger")
        return redirect(url_for("auth.cuentas_pendientes"))

    if rechazar_cuenta(cuenta_id):
        flash(f"La solicitud de {cuenta['nombre']} fue rechazada.", "success")
    else:
        flash("No se pudo rechazar la cuenta.", "danger")

    return redirect(url_for("auth.cuentas_pendientes"))


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Sesión cerrada correctamente.", "success")
    return redirect(url_for("auth.login"))