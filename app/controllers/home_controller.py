from flask import Blueprint, render_template, request, jsonify
from app.db import get_db
from psycopg2.extras import RealDictCursor
from datetime import datetime
from app.repositories.busqueda_repository import BusquedaRepository

home_bp = Blueprint('home', __name__)

@home_bp.route('/')
def index():
    db = get_db()
    cur = db.cursor(cursor_factory=RealDictCursor)

    # === ESTADÍSTICAS PRINCIPALES ===
    
    # Total de libros
    cur.execute("SELECT COUNT(*) as total FROM libros")
    total_libros = cur.fetchone()['total']
    
    # Libros disponibles
    cur.execute("""
        SELECT COUNT(*) as disponibles 
        FROM libros l 
        WHERE l.cantidad > 0 
        AND l.codigo NOT IN (
            SELECT pd.codigo_libro 
            FROM prestamo_detalles pd
            JOIN prestamos p ON pd.prestamo_id = p.id
            WHERE p.estado = 'Activo'
        )
    """)
    disponibles = cur.fetchone()['disponibles']
    
    # Préstamos activos
    cur.execute("""
        SELECT COUNT(DISTINCT p.id) as prestados 
        FROM prestamos p
        WHERE p.estado = 'Activo'
    """)
    prestados = cur.fetchone()['prestados']
    
    # Libros en mora
    cur.execute("""
        SELECT COUNT(DISTINCT p.id) as mora 
        FROM prestamos p
        WHERE p.estado = 'Activo' 
        AND p.fecha_devolucion_limite < CURRENT_TIMESTAMP
    """)
    en_mora = cur.fetchone()['mora']
    
  # === ALUMNOS CON PRÉSTAMOS ACTIVOS ===
    cur.execute("""
        SELECT COUNT(DISTINCT p.beneficiario) as alumnos 
        FROM prestamos p
        WHERE p.estado = 'Activo'
        AND p.tipo_prestamo = 'Alumno'
    """)
    alumnos_activos = cur.fetchone()['alumnos']
    
    # === PROFESORES CON PRÉSTAMOS ACTIVOS (NUEVO) ===
    cur.execute("""
        SELECT COUNT(DISTINCT p.beneficiario) as profesores 
        FROM prestamos p
        WHERE p.estado = 'Activo'
        AND p.tipo_prestamo = 'Profesor'
    """)
    profesores_activos = cur.fetchone()['profesores']
    
    # Préstamos de hoy
    cur.execute("""
        SELECT COUNT(DISTINCT p.id) as hoy 
        FROM prestamos p
        WHERE DATE(p.fecha_salida) = CURRENT_DATE
        AND p.estado = 'Activo'
    """)
    prestamos_hoy = cur.fetchone()['hoy']
    
    # Libros agregados este mes
    cur.execute("""
        SELECT COUNT(*) as este_mes 
        FROM libros 
        WHERE EXTRACT(MONTH FROM fecha_registro) = EXTRACT(MONTH FROM CURRENT_DATE)
        AND EXTRACT(YEAR FROM fecha_registro) = EXTRACT(YEAR FROM CURRENT_DATE)
    """)
    libros_mes = cur.fetchone()['este_mes']
    
    # Categoría más prestada
    cur.execute("""
        SELECT c.nombre, COUNT(*) as total_prestamos
        FROM prestamo_detalles pd
        JOIN libros l ON pd.codigo_libro = l.codigo
        JOIN categorias c ON l.categoria_id = c.id
        JOIN prestamos p ON pd.prestamo_id = p.id
        GROUP BY c.nombre
        ORDER BY total_prestamos DESC
        LIMIT 1
    """)
    cat_result = cur.fetchone()
    cat_mas_prestada = cat_result['nombre'] if cat_result else 'N/A'
    
    # === ALERTAS INTELIGENTES ===
    alertas = []
    
    # Libros que vencen mañana
    cur.execute("""
        SELECT COUNT(DISTINCT p.id) as vencen_manana 
        FROM prestamos p
        WHERE p.estado = 'Activo' 
        AND DATE(p.fecha_devolucion_limite) = CURRENT_DATE + INTERVAL '1 day'
    """)
    vencen_manana = cur.fetchone()['vencen_manana']
    if vencen_manana > 0:
        alertas.append({
            'tipo': 'warning',
            'mensaje': f'{vencen_manana} libros vencen mañana',
            'icono': 'fa-circle-exclamation'
        })
    
    # Libros sin prestar en más de un año
    cur.execute("""
        SELECT COUNT(*) as sin_prestar 
        FROM libros l
        WHERE l.codigo NOT IN (
            SELECT pd.codigo_libro FROM prestamo_detalles pd
            JOIN prestamos p ON pd.prestamo_id = p.id
            WHERE p.fecha_salida > CURRENT_DATE - INTERVAL '1 year'
        )
    """)
    sin_prestar = cur.fetchone()['sin_prestar']
    if sin_prestar > 0:
        alertas.append({
            'tipo': 'info',
            'mensaje': f'{sin_prestar} libros tienen más de un año sin prestarse',
            'icono': 'fa-clock'
        })
    
    # === MAPA DE CALOR DE ESTANTES ===
    cur.execute("""
        SELECT 
            l.ubicacion,
            COUNT(DISTINCT l.codigo) as total_libros,
            COUNT(DISTINCT CASE 
                WHEN p.estado = 'Activo' THEN pd.codigo_libro 
            END) as prestados
        FROM libros l
        LEFT JOIN prestamo_detalles pd ON l.codigo = pd.codigo_libro
        LEFT JOIN prestamos p ON pd.prestamo_id = p.id
        GROUP BY l.ubicacion
        ORDER BY l.ubicacion
    """)
    estantes = cur.fetchall()
    
    # Calcular porcentaje de ocupación
    for estante in estantes:
        total = estante['total_libros']
        prestados = estante['prestados']
        if total > 0:
            estante['porcentaje'] = int((prestados / total) * 100)
        else:
            estante['porcentaje'] = 0
    
    cur.close()
    
    fecha_actual = datetime.now().strftime('%d de %B de %Y')
    
    return render_template('home.html',
        total_libros=total_libros,
        disponibles=disponibles,
        prestados=prestados,
        en_mora=en_mora,
        alumnos_activos=alumnos_activos,
        profesores_activos=profesores_activos,
        prestamos_hoy=prestamos_hoy,
        libros_mes=libros_mes,
        cat_mas_prestada=cat_mas_prestada,
        alertas=alertas,
        estantes=estantes,
        fecha_actual=fecha_actual
    )

@home_bp.route('/buscar')
def buscar_global():
    """Endpoint para búsqueda universal"""
    termino = request.args.get('q', '').strip()
    
    if not termino:
        return jsonify({'usuarios': [], 'libros': [], 'prestamos': [], 'categorias': []})
    
    resultados = BusquedaRepository.buscar_global(termino)
    return jsonify(resultados)