from flask import g, current_app

def get_db():
    """
    Obtiene una conexión de base de datos del pool de la aplicación y
    la guarda en el contexto global 'g' de la petición actual.
    """
    if 'db' not in g:
        try:
            # Obtener una conexión del ThreadedConnectionPool inicializado en la app
            g.db = current_app.db_pool.getconn()
        except Exception as e:
            print(f"Error al obtener conexión del pool: {e}")
            return None
    return g.db

def close_db(e=None):
    """
    Cierra la conexión de la base de datos eliminándola del contexto 'g'
    y devolviéndola al pool de conexiones.
    """
    db = g.pop('db', None)
    if db is not None:
        try:
            current_app.db_pool.putconn(db)
        except Exception as e:
            print(f"Error al devolver conexión al pool: {e}")
