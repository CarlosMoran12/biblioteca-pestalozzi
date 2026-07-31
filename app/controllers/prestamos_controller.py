from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response
from app.repositories.prestamos_repository import PrestamosRepository
from app.repositories.usuarios_repository import UsuariosRepository
from app.repositories.historial_repository import HistorialRepository
from app.db import get_db
from psycopg2.extras import RealDictCursor
from datetime import date, datetime

prestamos_bp = Blueprint('prestamos', __name__)


def _parse_fecha_limite(fecha_raw):
    if not fecha_raw:
        return None, None

    if not isinstance(fecha_raw, str):
        return None, "La fecha de devolucion no tiene un formato valido."

    fecha_texto = fecha_raw.strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(fecha_texto, formato).date(), None
        except ValueError:
            continue

    return None, "La fecha de devolucion debe tener formato AAAA-MM-DD."


def _fecha_predeterminada(tipo_prestamo):
    fecha_limite = PrestamosRepository.calcular_fecha_limite(tipo_prestamo)
    if hasattr(fecha_limite, "date"):
        return fecha_limite.date()
    return fecha_limite

# --- RUTAS DE REGISTRO ---

@prestamos_bp.route('/nuevo', methods=['GET'])
def nuevo_prestamo_form():
    return render_template('prestamos_nuevo.html')

@prestamos_bp.route('/buscar_libro', methods=['GET'])
def buscar_libro_ajax():
    codigo = request.args.get('codigo', '').strip()
    if not codigo:
        return jsonify({'success': False, 'mensaje': 'Código vacío'}), 400
    
    libro = PrestamosRepository.buscar_libro_por_codigo(codigo)
    if not libro:
        return jsonify({'success': False, 'mensaje': 'Libro no encontrado'}), 404
    
    if libro.get('estado_prestamo') == 'Prestado':
        return jsonify({'success': False, 'mensaje': f'El libro "{libro["titulo"]}" ya está prestado'}), 409
    
    return jsonify({
        'success': True,
        'libro': {
            'codigo': libro['codigo'],
            'titulo': libro['titulo'],
            'autor': libro['autor'],
            'categoria': libro.get('categoria_nombre', 'N/A')
        }
    }), 200

@prestamos_bp.route('/registrar', methods=['POST'])
def registrar_prestamo():
    try:
        # 1. Obtener datos
        data = request.get_json() or {}
        
        tipo_prestamo = data.get('tipo_prestamo')
        beneficiario = data.get('beneficiario', '').strip()
        codigos_libros = data.get('libros', [])
        
        # 2. Validación básica
        if not tipo_prestamo or not beneficiario or not codigos_libros:
            return jsonify({'success': False, 'mensaje': 'Datos incompletos'}), 400

        if tipo_prestamo not in PrestamosRepository.LIMITES:
            return jsonify({'success': False, 'mensaje': 'Tipo de prestamo invalido'}), 400

        if not isinstance(codigos_libros, list):
            return jsonify({'success': False, 'mensaje': 'La lista de libros no es valida'}), 400

        documento_validado = beneficiario
        if tipo_prestamo in ['Alumno', 'Profesor']:
            valido, documento_validado, mensaje = UsuariosRepository.validar_documento_para_tipo(
                beneficiario,
                tipo_prestamo
            )
            if not valido:
                return jsonify({'success': False, 'mensaje': mensaje}), 400
        
        # 3. Validación de usuario registrado (solo para Alumno y Profesor)
        if tipo_prestamo in ['Alumno', 'Profesor']:
            usuario = UsuariosRepository.buscar_por_documento(documento_validado)
            if not usuario:
                return jsonify({
                    'success': False, 
                    'mensaje': f'{tipo_prestamo} no registrado.'
                }), 404
            
            # VALIDAR QUE EL TIPO DE USUARIO COINCIDA CON EL TIPO DE PRÉSTAMO
            if usuario.get('tipo_usuario') != tipo_prestamo:
                tipo_real = str(usuario.get('tipo_usuario') or 'usuario').lower()
                tipo_esperado = tipo_prestamo.lower()
                return jsonify({
                    'success': False, 
                    'mensaje': f'El documento corresponde a un {tipo_real}, no a un {tipo_esperado}.'
                }), 409

            beneficiario = usuario['documento_identidad']
        
        # 5. Lógica de fecha límite
        fecha_limite, error_fecha = _parse_fecha_limite(data.get("fecha_limite"))
        if error_fecha:
            return jsonify({'success': False, 'mensaje': error_fecha}), 400

        if not fecha_limite:
            fecha_limite = _fecha_predeterminada(tipo_prestamo)

        hoy = date.today()
        if fecha_limite < hoy:
            return jsonify({
                'success': False,
                'mensaje': 'La fecha de devolucion no puede ser anterior a la fecha actual.'
            }), 400

        if tipo_prestamo == 'Aula' and fecha_limite != hoy:
            return jsonify({
                'success': False,
                'mensaje': 'Los prestamos de Aula deben devolverse el mismo dia.'
            }), 400
            
        # 6. Inserción en base de datos
        exito, mensaje = PrestamosRepository.insert_prestamo_masivo(
            tipo_prestamo, 
            beneficiario, 
            fecha_limite, 
            codigos_libros
        )
        
        # 7. Respuesta
        return jsonify({'success': exito, 'mensaje': mensaje}), (200 if exito else 400)
            
    except Exception as e:
        print(f"Error al registrar prestamo: {e}")
        return jsonify({
            'success': False,
            'mensaje': 'Error interno al registrar el prestamo. Intentelo nuevamente.'
        }), 500

# --- RUTAS DE DEVOLUCIÓN ---

@prestamos_bp.route('/devolver', methods=['GET'])
def devolver_form():
    return render_template('prestamos_devolver.html')

@prestamos_bp.route('/buscar_prestamos_ajax', methods=['GET'])
def buscar_prestamos_ajax():
    """Busca préstamos activos por NIE/DUI"""
    documento = request.args.get('documento', '').strip()
    
    if not documento:
        return jsonify({'success': False, 'mensaje': 'Documento vacío'}), 400
    
    # Validación básica de formato (opcional pero recomendada)
    if '-' in documento and len(documento) != 10:
        return jsonify({'success': False, 'mensaje': 'Formato de DUI inválido'}), 400

    # 1. Verificar que el usuario exista
    usuario = UsuariosRepository.buscar_por_documento(documento)
    if not usuario:
        return jsonify({'success': False, 'mensaje': 'Usuario no registrado en el sistema'}), 404
    
    # 2. Buscar sus préstamos activos
    prestamos = PrestamosRepository.get_prestamos_activos_por_usuario(documento)
    
    if not prestamos:
        return jsonify({
            'success': True,
            'usuario': {'nombre': f"{usuario['nombre']} {usuario['apellido']}", 'tipo': usuario['tipo_usuario']},
            'prestamos': [],
            'mensaje': 'Este usuario no tiene préstamos activos actualmente.'
        }), 200
    
    return jsonify({
        'success': True,
        'usuario': {'nombre': f"{usuario['nombre']} {usuario['apellido']}", 'tipo': usuario['tipo_usuario']},
        'prestamos': prestamos
    }), 200

@prestamos_bp.route('/devolver', methods=['POST'])
def registrar_devolucion():
    """Procesa la devolución con validaciones de seguridad"""
    prestamo_id = request.form.get('prestamo_id')
    beneficiario = request.form.get('beneficiario') # Se envía oculto desde el front para validar
    
    if not prestamo_id or not beneficiario:
        flash("Datos incompletos para procesar la devolución", "error")
        return redirect(url_for('prestamos.devolver_form'))
    
    exito, mensaje = PrestamosRepository.devolver_prestamo_seguro(prestamo_id, beneficiario)
    
    if exito:
        flash(f"✅ {mensaje}", "success")
    else:
        flash(f"❌ {mensaje}", "error")
        
    return redirect(url_for('prestamos.devolver_form'))

@prestamos_bp.route('/devolver_libro', methods=['POST'])
def devolver_libro_individual():
    """Devuelve un solo libro de un préstamo"""
    prestamo_id = request.form.get('prestamo_id')
    codigo_libro = request.form.get('codigo_libro')
    beneficiario = request.form.get('beneficiario')
    
    if not all([prestamo_id, codigo_libro, beneficiario]):
        flash("Datos incompletos", "error")
        return redirect(url_for('prestamos.devolver_form'))
    
    exito, mensaje = PrestamosRepository.devolver_libro_individual(
        prestamo_id, codigo_libro, beneficiario
    )
    
    if exito:
        flash(f"✅ {mensaje}", "success")
    else:
        flash(f"❌ {mensaje}", "error")
        
    return redirect(url_for('prestamos.devolver_form'))

# --- RUTAS DE CONSULTA E INFORMES ---

@prestamos_bp.route('/activos')
def prestamos_activos():
    prestamos = PrestamosRepository.get_prestamos_activos()
    return render_template('prestamos_activos.html', prestamos=prestamos)

@prestamos_bp.route('/vencidos')
def vencidos():
    db = get_db()
    cur = db.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT p.id, p.tipo_prestamo, p.beneficiario, p.fecha_salida, p.fecha_devolucion_limite, 
               COUNT(pd.codigo_libro) as total_libros, CURRENT_DATE - p.fecha_devolucion_limite as dias_mora
        FROM prestamos p
        LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
        WHERE p.estado = 'Activo' AND p.fecha_devolucion_limite < CURRENT_DATE
        GROUP BY p.id
        ORDER BY dias_mora DESC
    """)
    lista_vencidos = cur.fetchall()
    cur.close()
    return render_template('prestamos_vencidos.html', vencidos=lista_vencidos)

@prestamos_bp.route('/historial')
def historial():
    """Historial completo de préstamos con filtros"""
    filtros = {
        'fecha_desde': request.args.get('fecha_desde', ''),
        'fecha_hasta': request.args.get('fecha_hasta', ''),
        'usuario': request.args.get('usuario', ''),
        'libro': request.args.get('libro', ''),
        'categoria': request.args.get('categoria', ''),
        'estado': request.args.get('estado', 'Todos'),
        'tipo_usuario': request.args.get('tipo_usuario', 'Todos')
    }

    kpis = HistorialRepository.get_kpis_historial()
    historial_data = HistorialRepository.get_historial(filtros)
    categorias = HistorialRepository.get_categorias()

    return render_template('historial.html',
                          kpis=kpis,
                          historial=historial_data,
                          categorias=categorias,
                          filtros=filtros)

@prestamos_bp.route('/historial/exportar')
def historial_exportar():
    """Exporta el historial filtrado a Excel"""
    filtros = {
        'fecha_desde': request.args.get('fecha_desde', ''),
        'fecha_hasta': request.args.get('fecha_hasta', ''),
        'usuario': request.args.get('usuario', ''),
        'libro': request.args.get('libro', ''),
        'categoria': request.args.get('categoria', ''),
        'estado': request.args.get('estado', 'Todos'),
        'tipo_usuario': request.args.get('tipo_usuario', 'Todos')
    }

    historial_data = HistorialRepository.get_historial(filtros)

    # Generar HTML que Excel puede abrir como tabla
    html = """
    <html xmlns:o="urn:schemas-microsoft-com:office:office"
          xmlns:x="urn:schemas-microsoft-com:office:excel"
          xmlns="http://www.w3.org/TR/REC-html40">
    <head><meta charset="utf-8"></head>
    <body>
    <table border="1">
        <tr style="background:#4f46e5;color:white;font-weight:bold;">
            <th>ID</th><th>Usuario</th><th>Tipo</th><th>Libros</th>
            <th>Fecha Salida</th><th>Fecha Límite</th><th>Estado</th>
        </tr>
    """

    for h in historial_data:
        estado_color = {
            'Devuelto': '#10b981',
            'Activo': '#3b82f6',
            'Vencido': '#ef4444'
        }.get(h.get('estado_real'), '#6b7280')

        # Formato de fecha seguro para evitar errores si es None o string
        fs = h.get('fecha_salida')
        fecha_salida_str = fs.strftime('%d/%m/%Y %H:%M') if hasattr(fs, 'strftime') else str(fs or '')
        
        fl = h.get('fecha_devolucion_limite')
        fecha_limite_str = fl.strftime('%d/%m/%Y %H:%M') if hasattr(fl, 'strftime') else str(fl or '')

        html += f"""
        <tr>
            <td>{h.get('prestamo_id', '')}</td>
            <td>{h.get('nombre_usuario', '')} {h.get('apellido_usuario', '')}</td>
            <td>{h.get('tipo_usuario', '')}</td>
            <td>{h.get('titulos_libros', '')}</td>
            <td>{fecha_salida_str}</td>
            <td>{fecha_limite_str}</td>
            <td style="background:{estado_color};color:white;font-weight:bold;">{h.get('estado_real', '')}</td>
        </tr>
        """

    html += "</table></body></html>"

    response = make_response(html)
    response.headers['Content-Type'] = 'application/vnd.ms-excel'
    response.headers['Content-Disposition'] = 'attachment; filename=historial_prestamos.xls'
    return response
