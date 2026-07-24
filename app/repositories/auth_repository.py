from app.db import get_db


def buscar_cuenta_por_usuario(usuario):
    """
    Busca una cuenta por su nombre de usuario.

    Devuelve un diccionario si encuentra la cuenta.
    Devuelve None si no existe.
    """

    db = get_db()

    if db is None:
        return None

    cursor = db.cursor()

    try:
        cursor.execute(
            """
            SELECT
                id,
                nombre,
                usuario,
                password_hash,
                rol,
                activo,
                fecha_creacion
            FROM cuentas
            WHERE LOWER(usuario) = LOWER(%s)
            LIMIT 1
            """,
            (usuario.strip(),),
        )

        fila = cursor.fetchone()

        if fila is None:
            return None

        return {
            "id": fila[0],
            "nombre": fila[1],
            "usuario": fila[2],
            "password_hash": fila[3],
            "rol": fila[4],
            "activo": fila[5],
            "fecha_creacion": fila[6],
        }

    except Exception as error:
        print(
            "Error al buscar la cuenta por usuario: "
            f"{error}"
        )
        return None

    finally:
        cursor.close()


def crear_cuenta(
    nombre,
    usuario,
    password_hash,
    rol="Consulta",
    activo=True,
):
    """
    Crea una cuenta nueva y devuelve su ID.
    """

    db = get_db()

    if db is None:
        raise ConnectionError(
            "No se pudo obtener una conexión con la base de datos."
        )

    cursor = db.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO cuentas (
                nombre,
                usuario,
                password_hash,
                rol,
                activo
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                nombre.strip(),
                usuario.strip().lower(),
                password_hash,
                rol,
                activo,
            ),
        )

        cuenta_id = cursor.fetchone()[0]

        db.commit()

        return cuenta_id

    except Exception:
        db.rollback()
        raise

    finally:
        cursor.close()


def existe_usuario(usuario):
    """
    Comprueba si un nombre de usuario ya existe.
    """

    db = get_db()

    if db is None:
        return False

    cursor = db.cursor()

    try:
        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM cuentas
                WHERE LOWER(usuario) = LOWER(%s)
            )
            """,
            (usuario.strip(),),
        )

        resultado = cursor.fetchone()

        return bool(resultado[0])

    except Exception as error:
        print(
            "Error al comprobar la existencia del usuario: "
            f"{error}"
        )
        return False

    finally:
        cursor.close()