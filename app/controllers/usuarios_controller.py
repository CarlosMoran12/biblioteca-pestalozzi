from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime
from app.repositories.usuarios_repository import UsuariosRepository
from psycopg2.extras import RealDictCursor
from app.db import get_db
from app.repositories.expediente_repository import ExpedienteRepository

usuarios_bp = Blueprint('usuarios', __name__)

@usuarios_bp.route('/nuevo', methods=['GET'])
def nuevo_usuario_form():
    """Muestra el formulario de registro de usuario"""
    return render_template('usuarios_form.html')
@usuarios_bp.route('/registrar', methods=['POST'])
def registrar_usuario():
    """Procesa el registro de un nuevo usuario"""
    documento = request.form.get('documento_identidad', '').strip()
    nombre = request.form.get('nombre', '').strip()
    apellido = request.form.get('apellido', '').strip()
    tipo_usuario = request.form.get('tipo_usuario')
    grado = request.form.get('grado', '').strip()
    seccion = request.form.get('seccion', '').strip()
    correo = request.form.get('correo', '').strip()
    telefono = request.form.get('telefono', '').strip()
    
    # Validaciones básicas
    if not documento or not nombre or not apellido or not tipo_usuario:
        flash("Error: Documento, nombre, apellido y tipo son obligatorios", "error")
        return redirect(url_for('usuarios.nuevo_usuario_form'))
    
    # ✅ NUEVO: Validación previa - ¿Ya existe este documento?
    usuario_existente = UsuariosRepository.buscar_por_documento(documento)
    if usuario_existente:
        nombre_existente = f"{usuario_existente['nombre']} {usuario_existente['apellido']}"
        flash(f"️ El DUI/NIE '{documento}' ya está registrado y pertenece a '{nombre_existente}'. No se puede duplicar.", "error")
        return redirect(url_for('usuarios.nuevo_usuario_form'))
    
    # Si no existe, proceder con el registro
    usuario, error = UsuariosRepository.insert_usuario(
        documento_identidad=documento,
        nombre=nombre,
        apellido=apellido,
        tipo_usuario=tipo_usuario,
        grado=grado if grado else None,
        seccion=seccion if seccion else None,
        correo=correo if correo else None,
        telefono=telefono if telefono else None
    )
    
    if usuario:
        flash(f"✅ Usuario registrado exitosamente: {nombre} {apellido}", "success")
        return redirect(url_for('usuarios.lista_usuarios'))
    else:
        flash(f"❌ {error}", "error")
        return redirect(url_for('usuarios.nuevo_usuario_form'))
@usuarios_bp.route('/buscar_ajax', methods=['GET'])
def buscar_usuario_ajax():
    """Endpoint AJAX para buscar usuario por documento con estadísticas"""
    documento = request.args.get('documento', '').strip()
    tipo_solicitado = request.args.get('tipo', '').strip()
    
    if not documento:
        return jsonify({
            'success': False,
            'encontrado': False,
            'mensaje': 'Documento vacio.'
        }), 400

    if tipo_solicitado not in ('Alumno', 'Profesor'):
        return jsonify({
            'success': False,
            'encontrado': False,
            'mensaje': 'Tipo de usuario invalido.'
        }), 400
    
    if tipo_solicitado:
        valido, documento_busqueda, mensaje = UsuariosRepository.validar_documento_para_tipo(
            documento,
            tipo_solicitado
        )
        if not valido:
            return jsonify({
                'success': False,
                'encontrado': False,
                'mensaje': mensaje
            }), 400
    else:
        documento_busqueda = documento

    try:
        usuario = UsuariosRepository.buscar_por_documento(documento_busqueda)
    except Exception as error:
        print(f"Error al verificar usuario: {error}")
        return jsonify({
            'success': False,
            'encontrado': False,
            'mensaje': 'No se pudo verificar el usuario.'
        }), 500

    if usuario and tipo_solicitado and usuario.get('tipo_usuario') != tipo_solicitado:
        tipo_real = str(usuario.get('tipo_usuario') or 'usuario').lower()
        tipo_esperado = tipo_solicitado.lower()
        return jsonify({
            'success': False,
            'encontrado': False,
            'mensaje': f'El documento corresponde a un {tipo_real}, no a un {tipo_esperado}.'
        }), 409
    
    if usuario:
        # Calcular estadísticas del usuario
        db = get_db()
        if not db:
            return jsonify({
                'success': False,
                'encontrado': False,
                'mensaje': 'No se pudo verificar el usuario.'
            }), 500

        cur = db.cursor(cursor_factory=RealDictCursor)
        documento_normalizado = UsuariosRepository.normalizar_documento(
            usuario['documento_identidad']
        )
        
        try:
            # 1. Total de libros prestados actualmente (préstamos activos)
            cur.execute("""
                SELECT COUNT(pd.codigo_libro) as total_libros_prestados
                FROM prestamos p
                LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
                WHERE REPLACE(REPLACE(UPPER(p.beneficiario), '-', ''), ' ', '') = %s
                  AND p.estado = 'Activo'
            """, (documento_normalizado,))
            resultado = cur.fetchone()
            total_libros = int(resultado['total_libros_prestados']) if resultado else 0
            
            # 2. Calcular multas (días de mora acumulados)
            cur.execute("""
                SELECT COALESCE(SUM(CURRENT_DATE - p.fecha_devolucion_limite), 0) as dias_mora_total
                FROM prestamos p
                WHERE REPLACE(REPLACE(UPPER(p.beneficiario), '-', ''), ' ', '') = %s
                  AND p.estado = 'Activo' 
                  AND p.fecha_devolucion_limite < CURRENT_DATE
            """, (documento_normalizado,))
            resultado = cur.fetchone()
            multas = int(resultado['dias_mora_total']) if resultado else 0
            
            # 3. Días desde el último préstamo (TODOS los préstamos, no solo activos)
                      # 3. Días desde el último préstamo
            cur.execute("""
                SELECT 
                    MAX(fecha_salida) as ultima_fecha
                FROM prestamos
                WHERE REPLACE(REPLACE(UPPER(beneficiario), '-', ''), ' ', '') = %s
            """, (documento_normalizado,))
            resultado = cur.fetchone()
            
            if resultado and resultado['ultima_fecha']:
                from datetime import datetime, timedelta
                ultima_fecha = resultado['ultima_fecha']
                
                # Calcular diferencia
                ahora = datetime.now()
                diferencia = ahora - ultima_fecha
                
                if diferencia.days == 0:
                    # Si es hoy, mostrar horas/minutos
                    horas = diferencia.seconds // 3600
                    if horas == 0:
                        minutos = diferencia.seconds // 60
                        dias_ultimo = f"Hace {minutos} min"
                    else:
                        dias_ultimo = f"Hace {horas}h"
                elif diferencia.days == 1:
                    dias_ultimo = "Ayer"
                else:
                    dias_ultimo = f"Hace {diferencia.days} días"
            else:
                dias_ultimo = 'N/A'
        except Exception as error:
            print(f"Error al calcular estadisticas del usuario: {error}")
            return jsonify({
                'success': False,
                'encontrado': False,
                'mensaje': 'No se pudo verificar el usuario.'
            }), 500
        finally:
            cur.close()
        
        return jsonify({
            'success': True,
            'encontrado': True,
            'id': usuario['id'],
            'nombre': usuario['nombre'],
            'apellido': usuario['apellido'],
            'nombre_completo': f"{usuario['nombre']} {usuario['apellido']}",
            'tipo_usuario': usuario['tipo_usuario'],
            'usuario': {
                'id': usuario['id'],
                'documento': usuario['documento_identidad'],
                'documento_normalizado': documento_normalizado,
                'nombre_completo': f"{usuario['nombre']} {usuario['apellido']}",
                'tipo': usuario['tipo_usuario'],
                'grado': usuario.get('grado', ''),
                'seccion': usuario.get('seccion', ''),
                'total_prestamos': total_libros,
                'multas': multas,
                'dias_ultimo_prestamo': dias_ultimo
            }
        }), 200
    else:
        return jsonify({
            'success': False,
            'encontrado': False,
            'mensaje': f'{tipo_solicitado} no registrado.'
        }), 404
@usuarios_bp.route('/lista')
def lista_usuarios():
    """Muestra la lista de todos los usuarios registrados"""
    tipo_filtro = request.args.get('tipo')
    usuarios = UsuariosRepository.get_todos_usuarios(tipo_filtro)
    return render_template('usuarios_lista.html', usuarios=usuarios, tipo_filtro=tipo_filtro)


@usuarios_bp.route('/editar/<int:id>', methods=['GET', 'POST'])
def editar_usuario(id):
    """Editar un usuario"""

    usuario = UsuariosRepository.buscar_por_id(id)

    if not usuario:
        flash("Usuario no encontrado.", "error")
        return redirect(url_for('usuarios.lista_usuarios'))

    if request.method == 'POST':

        nombre = request.form.get('nombre', '').strip()
        apellido = request.form.get('apellido', '').strip()
        tipo_usuario = request.form.get('tipo_usuario')
        grado = request.form.get('grado', '').strip()
        seccion = request.form.get('seccion', '').strip()
        correo = request.form.get('correo', '').strip()
        telefono = request.form.get('telefono', '').strip()

        success = UsuariosRepository.update_usuario(
            usuario_id=id,
            nombre=nombre,
            apellido=apellido,
            tipo_usuario=tipo_usuario,
            grado=grado if grado else None,
            seccion=seccion if seccion else None,
            correo=correo if correo else None,
            telefono=telefono if telefono else None
        )

        if success:
            flash("✅ Usuario actualizado correctamente.", "success")
            return redirect(url_for('usuarios.lista_usuarios'))

        flash("❌ No se pudo actualizar el usuario.", "error")

    return render_template(
        'editar_usuario.html',
        usuario=usuario
    )


@usuarios_bp.route('/eliminar/<int:id>', methods=['POST'])
def eliminar_usuario(id):
    """Eliminar un usuario (con validación de préstamos activos)"""

    usuario = UsuariosRepository.buscar_por_id(id)

    if not usuario:
        flash("Usuario no encontrado.", "error")
        return redirect(url_for('usuarios.lista_usuarios'))

    # Ahora delete_usuario retorna una tupla (exito, mensaje)
    exito, mensaje = UsuariosRepository.delete_usuario(id)

    if exito:
        flash(
            f"✅ Usuario '{usuario['nombre']} {usuario['apellido']}' eliminado correctamente.",
            "success"
        )
    else:
        # Mostrar el mensaje específico del error
        flash(f"❌ {mensaje}", "error")

    return redirect(url_for('usuarios.lista_usuarios'))

@usuarios_bp.route('/perfil/<int:usuario_id>')
def perfil_usuario(usuario_id):
    """Redirige al expediente completo del usuario (Fase 3)"""
    from app.db import get_db
    from psycopg2.extras import RealDictCursor
    
    db = get_db()
    cur = db.cursor(cursor_factory=RealDictCursor)
    
    # 1. Obtener el documento del usuario usando su ID
    cur.execute("SELECT documento_identidad FROM usuarios WHERE id = %s", (usuario_id,))
    resultado = cur.fetchone()
    cur.close()
    
    if resultado:
        # 2. Redirigir a la ruta del expediente que ya creamos
        return redirect(url_for('usuarios.expediente_usuario', documento=resultado['documento_identidad']))
    else:
        flash("Usuario no encontrado", "error")
        return redirect(url_for('usuarios.lista_usuarios'))


@usuarios_bp.route('/expediente/<documento>')
def expediente_usuario(documento):
    """Expediente completo del usuario"""
    expediente = ExpedienteRepository.get_expediente_usuario(documento)
    
    if not expediente:
        flash('Usuario no encontrado', 'error')
        return redirect(url_for('usuarios.lista_usuarios'))
    
    return render_template('expediente_usuario.html', expediente=expediente)


@usuarios_bp.route('/expediente/<documento>/nota', methods=['POST'])
def agregar_nota_usuario(documento):
    """Agrega una nota privada al usuario"""
    nota = request.form.get('nota', '').strip()
    
    if nota:
        ExpedienteRepository.agregar_nota_usuario(documento, nota)
        flash('Nota agregada correctamente', 'success')
    
    return redirect(url_for('usuarios.expediente_usuario', documento=documento))
