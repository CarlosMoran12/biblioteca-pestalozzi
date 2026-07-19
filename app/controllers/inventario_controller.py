from flask import Blueprint, request, redirect, url_for, flash, render_template, send_file
from io import BytesIO
import pandas as pd

from app.db import get_db
from psycopg2.extras import RealDictCursor
from app.repositories.inventario_repository import InventarioRepository
from app.repositories.expediente_repository import ExpedienteRepository

inventario_bp = Blueprint('inventario', __name__)

# ==========================================
# 1. RUTA PRINCIPAL: Mostrar la tabla de inventario
# ==========================================
@inventario_bp.route('/')
def index():
    """Muestra la vista principal del inventario (tabla de libros)"""
    # Se eliminó 'db = get_db()' porque no se usaba y podía causar fugas de conexión.
    # El repositorio ya maneja sus propias conexiones a la BD.
    
    # 1. Parámetros de búsqueda y paginación
    busqueda = request.args.get('q', '').strip()
    try:
        page = int(request.args.get('page', 1))
        if page < 1:
            page = 1
    except ValueError:
        page = 1
        
    per_page = 50
    offset = (page - 1) * per_page
    
    # 2. Obtener categorías
    categorias = InventarioRepository.get_todas_categorias()
    
    # 3. Obtener libros paginados CON información de préstamo
    libros = InventarioRepository.get_libros_paginados_con_prestamo(busqueda, per_page, offset)
    
    # 4. Obtener total para la paginación
    total_libros = InventarioRepository.get_total_libros(busqueda)
    total_pages = (total_libros + per_page - 1) // per_page
    
    # 5. Obtener los next_codes para el autogenerado en JS
    next_codes = InventarioRepository.get_next_codes_by_category()
    
    # Renderizamos la plantilla dashboard.html con la nueva metadata
    return render_template('dashboard.html', 
                           libros=libros, 
                           categorias=categorias, 
                           next_codes=next_codes,
                           busqueda=busqueda,
                           page=page,
                           total_pages=total_pages,
                           total_libros=total_libros)

# ==========================================
# 2. RUTAS DE ACCIÓN (Guardar, Eliminar, Exportar, etc.)
# ==========================================
@inventario_bp.route('/save_book', methods=['POST'])
def save_book():
    action_type = request.form.get('action_type', 'create')
    codigo = request.form.get('codigo')
    original_codigo = request.form.get('original_codigo')
    titulo = request.form.get('titulo')
    autor = request.form.get('autor')
    categoria_id = request.form.get('categoria_id')
    estado = request.form.get('estado') or 'Nuevo'  # Si llega vacío, usa 'Nuevo' por defecto
    ubicacion = request.form.get('ubicacion')
    
    try:
        cantidad = int(request.form.get('cantidad', 1))
        precio_unitario = float(request.form.get('precio_unitario', 0.0))
    except ValueError:
        flash("Error: Cantidad o precio unitario inválidos", "error")
        return redirect(url_for('inventario.index'))
    
    try:
        if action_type == 'create':
            cat_id = int(categoria_id)
            cat_row = InventarioRepository.get_categoria_by_id(cat_id)
            if not cat_row:
                flash("Error: Categoría no encontrada.", "error")
                return redirect(url_for('inventario.index'))
                
            # CORREGIDO: Se usa .get('nombre', '') por si el repositorio devuelve un diccionario (RealDictCursor)
            # en lugar de una tupla, evitando un KeyError al usar cat_row[0]
            cat_name = cat_row.get('nombre', '') if isinstance(cat_row, dict) else str(cat_row[0])
            cat_name_clean = cat_name.replace(" ", "")
            
            # Buscamos el siguiente código de manera eficiente
            next_num = InventarioRepository.get_next_num_for_category(cat_id, cat_name_clean)
            
            # Armamos el lote de inserción (Bulk Insert)
            libros_data = []
            for _ in range(cantidad):
                nuevo_codigo = f"10683{cat_name_clean}{next_num:03d}"
                libros_data.append((nuevo_codigo, titulo, autor, categoria_id, estado, ubicacion, 1, precio_unitario))
                next_num += 1
                
            exito, mensaje = InventarioRepository.insert_libros_lote(libros_data)
            
            if exito:
                if cantidad == 1:
                    flash("1 libro registrado exitosamente.", "success")
                else:
                    flash(f"{cantidad} copias registradas exitosamente de forma secuencial.", "success")
            else:
                flash(f"Error al registrar libro(s): {mensaje}", "error")
            
        elif action_type == 'update':
            InventarioRepository.update_libro(
                original_codigo, titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario
            )
            flash("Libro actualizado correctamente", "success")
            
    except Exception as e:
        flash(f"Error al guardar: {str(e)}", "error")
        
    return redirect(url_for('inventario.index'))

@inventario_bp.route('/delete_book/<codigo>', methods=['POST'])
def delete_book(codigo):
    try:
        InventarioRepository.delete_libro(codigo)
        flash("Libro eliminado correctamente", "success")
    except Exception as e:
        flash(f"Error al eliminar: {str(e)}", "error")
    return redirect(url_for('inventario.index'))

@inventario_bp.route('/add_categoria', methods=['POST'])
def add_categoria():
    nombre = request.form.get('nombre_categoria')
    if nombre:
        exito = InventarioRepository.insert_categoria(nombre)
        if exito:
            flash("Categoría agregada exitosamente", "success")
        else:
            flash("Error: Es posible que la categoría ya exista", "error")
    return redirect(url_for('inventario.index'))

@inventario_bp.route('/delete_categoria/<int:id>', methods=['POST'])
def delete_categoria(id):
    try:
        InventarioRepository.delete_categoria(id)
        flash("Categoría eliminada", "success")
    except ValueError as ve:
        flash(str(ve), "error")
    except Exception as e:
        flash(f"Error al eliminar categoría: {str(e)}", "error")
    return redirect(url_for('inventario.index'))

# ==========================================
# 3. EXPORTACIÓN DE INVENTARIO A EXCEL
# ==========================================
@inventario_bp.route('/exportar')
@inventario_bp.route('/exportar/<int:categoria_id>')
def exportar_inventario(categoria_id=None):
    if categoria_id:
        data = InventarioRepository.get_libros_por_categoria(categoria_id)
        nombre = f"inventario_categoria_{categoria_id}.xlsx"
    else:
        data = InventarioRepository.get_todos_para_exportar()
        nombre = "inventario_general.xlsx"

    if not data:
        return "No hay datos para exportar", 404

    df = pd.DataFrame(data)
    output = BytesIO()

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(
            writer,
            index=False,
            sheet_name='Inventario'
        )

    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name=nombre,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

# ==========================================
# 4. EXPEDIENTE DE LIBRO
# ==========================================
@inventario_bp.route('/expediente/<codigo>')
def expediente_libro(codigo):
    """Expediente completo del libro"""
    expediente = ExpedienteRepository.get_expediente_libro(codigo)
    
    if not expediente:
        flash('Libro no encontrado', 'error')
        return redirect(url_for('inventario.index'))
    
    return render_template('expediente_libro.html', expediente=expediente)