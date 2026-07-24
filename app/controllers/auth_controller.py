from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import (
    check_password_hash,
    generate_password_hash,
)

from app.repositories.auth_repository import (
    buscar_cuenta_por_usuario,
    crear_cuenta,
    existe_usuario,
)


auth_bp = Blueprint("auth", __name__)


# =========================================================
# INICIAR SESIÓN
# =========================================================
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("usuario_id"):
        url_for(
            "reportes.dashboard"
        )

    if request.method == "POST":
        usuario = request.form.get(
            "usuario",
            "",
        ).strip()

        password = request.form.get(
            "password",
            "",
        )

        if not usuario or not password:
            flash(
                "Ingresa tu usuario y contraseña.",
                "warning",
            )

            return render_template(
                "login.html",
                usuario=usuario,
            )

        cuenta = buscar_cuenta_por_usuario(usuario)

        if cuenta is None:
            flash(
                "Usuario o contraseña incorrectos.",
                "danger",
            )

            return render_template(
                "login.html",
                usuario=usuario,
            )

        if not cuenta["activo"]:
            flash(
                "Tu cuenta todavía no ha sido activada. "
                "Contacta al administrador de la biblioteca.",
                "warning",
            )

            return render_template(
                "login.html",
                usuario=usuario,
            )

        password_correcta = check_password_hash(
            cuenta["password_hash"],
            password,
        )

        if not password_correcta:
            flash(
                "Usuario o contraseña incorrectos.",
                "danger",
            )

            return render_template(
                "login.html",
                usuario=usuario,
            )

        session.clear()

        session["usuario_id"] = cuenta["id"]
        session["nombre"] = cuenta["nombre"]
        session["usuario"] = cuenta["usuario"]
        session["rol"] = cuenta["rol"]

        flash(
            f"Bienvenido, {cuenta['nombre']}.",
            "success",
        )

        return redirect(
            url_for("reportes.dashboard")
        )

    return render_template("login.html")


# =========================================================
# REGISTRAR CUENTA
# =========================================================
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("usuario_id"):
        return redirect(
            url_for("reportes.dashboard")
        )

    if request.method == "POST":
        nombre = request.form.get(
            "nombre",
            "",
        ).strip()

        usuario = request.form.get(
            "usuario",
            "",
        ).strip().lower()

        password = request.form.get(
            "password",
            "",
        )

        confirmar_password = request.form.get(
            "confirmar_password",
            "",
        )

        # ---------------------------------------------
        # Validaciones
        # ---------------------------------------------
        if not nombre:
            flash(
                "Ingresa tu nombre completo.",
                "warning",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if len(nombre) < 5:
            flash(
                "El nombre completo debe tener "
                "al menos 5 caracteres.",
                "warning",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if not usuario:
            flash(
                "Ingresa un nombre de usuario.",
                "warning",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if len(usuario) < 4:
            flash(
                "El usuario debe tener al menos "
                "4 caracteres.",
                "warning",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if " " in usuario:
            flash(
                "El nombre de usuario no puede contener espacios.",
                "warning",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if len(password) < 8:
            flash(
                "La contraseña debe tener al menos "
                "8 caracteres.",
                "warning",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if password != confirmar_password:
            flash(
                "Las contraseñas no coinciden.",
                "danger",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        if existe_usuario(usuario):
            flash(
                f"El usuario '{usuario}' ya está registrado.",
                "danger",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

        password_hash = generate_password_hash(password)

        try:
            crear_cuenta(
                nombre=nombre,
                usuario=usuario,
                password_hash=password_hash,
                rol="Consulta",
                activo=False,
            )

            flash(
                "Tu cuenta fue creada correctamente. "
                "Un administrador debe activarla "
                "antes de que puedas iniciar sesión.",
                "success",
            )

            return redirect(
                url_for("auth.login")
            )

        except Exception as error:
            print(
                "Error al registrar la cuenta: "
                f"{error}"
            )

            flash(
                "No se pudo crear la cuenta. "
                "Inténtalo nuevamente.",
                "danger",
            )

            return render_template(
                "register.html",
                nombre=nombre,
                usuario=usuario,
            )

    return render_template("register.html")


# =========================================================
# CERRAR SESIÓN
# =========================================================
@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()

    flash(
        "Sesión cerrada correctamente.",
        "success",
    )

    return redirect(
        url_for("auth.login")
    )