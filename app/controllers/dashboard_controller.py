from flask import Blueprint, render_template
from psycopg2.extras import RealDictCursor
from app.db import get_db

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
def index():
    db = get_db()
    if not db:
        return """
        <div style="font-family: sans-serif; text-align: center; margin-top: 50px;">
            <h2 style="color: red;">Error crítico: No se puede conectar a PostgreSQL.</h2>
            <p>Por favor verifica que el servicio de PostgreSQL esté en ejecución y que las credenciales sean correctas.</p>
        </div>
        """, 500
    
    cur = db.cursor(cursor_factory=RealDictCursor)
    
    # 1. Obtener todas las categorías
    cur.execute('SELECT * FROM categorias ORDER BY nombre ASC')
    categorias = cur.fetchall()
    
    # 2. Obtener libros con alias 'estado' para el frontend
    cur.execute('''
        SELECT l.*, c.nombre as categoria_nombre, l.estado as estado_prestamo
        FROM libros l 
        LEFT JOIN categorias c ON l.categoria_id = c.id 
        ORDER BY l.codigo DESC
    ''')
    libros = cur.fetchall()
    
    # 3. Lógica de códigos automáticos para el frontend
    cur.execute("SELECT id, nombre FROM categorias")
    raw_categorias = cur.fetchall()
    
    cur.execute("SELECT codigo, categoria_id FROM libros")
    raw_libros = cur.fetchall()
    
    cur.close()
    
    next_codes = {}
    for cat in raw_categorias:
        cat_id = cat['id']
        cat_name_clean = cat['nombre'].replace(" ", "")
        prefix = f"10683{cat_name_clean}"
        
        max_num = 0
        for libro in raw_libros:
            if libro['categoria_id'] == cat_id:
                codigo = libro['codigo']
                if codigo.startswith(prefix):
                    num_str = codigo[len(prefix):]
                    if num_str.isdigit():
                        num = int(num_str)
                        if num > max_num:
                            max_num = num
        next_codes[cat_id] = max_num + 1
    
    # Renderizar el dashboard con los datos
    return render_template('dashboard.html', 
                           libros=libros, 
                           categorias=categorias, 
                           next_codes=next_codes)