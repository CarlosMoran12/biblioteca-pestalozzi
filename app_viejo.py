from flask import Flask, render_template_string, request, redirect, url_for, send_file, flash
import psycopg2
from psycopg2.extras import RealDictCursor
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from io import BytesIO
import os

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_flash_messages'

from app.db import get_db_connection, init_db

def get_next_codes_by_category():
    conn = get_db_connection()
    if not conn:
        return {}
    
    cur = conn.cursor()
    cur.execute("SELECT id, nombre FROM categorias")
    categorias = cur.fetchall()
    
    cur.execute("SELECT codigo, categoria_id FROM libros")
    libros = cur.fetchall()
    cur.close()
    conn.close()
    
    next_codes = {}
    for cat in categorias:
        cat_id = cat[0]
        # Reemplazamos los espacios del nombre en Python
        cat_name_clean = cat[1].replace(" ", "")
        prefix = f"10683{cat_name_clean}"
        
        max_num = 0
        for libro in libros:
            if libro[1] == cat_id:
                codigo = libro[0]
                if codigo.startswith(prefix):
                    num_str = codigo[len(prefix):]
                    if num_str.isdigit():
                        num = int(num_str)
                        if num > max_num:
                            max_num = num
        # Siguiente número disponible para esta categoría
        next_codes[cat_id] = max_num + 1
        
    return next_codes

# ==========================================
# PLANTILLA HTML INTEGRADA (TailwindCSS)
# ==========================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sistema de Biblioteca - Red Local</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
        body { font-family: 'Inter', sans-serif; background-color: #f8fafc; }
        .glass { background: rgba(255, 255, 255, 0.98); backdrop-filter: blur(10px); border: 1px solid rgba(226, 232, 240, 0.8); }
        .transition-all { transition-property: all; transition-timing-function: cubic-bezier(0.4, 0, 0.2, 1); transition-duration: 300ms; }
        ::-webkit-scrollbar { width: 8px; height: 8px; }
        ::-webkit-scrollbar-track { background: #f1f5f9; border-radius: 4px; }
        ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: #94a3b8; }
        .modal { display: none; position: fixed; z-index: 50; left: 0; top: 0; width: 100%; height: 100%; background-color: rgba(15, 23, 42, 0.5); backdrop-filter: blur(4px); }
        .modal-content { background-color: white; margin: 5% auto; padding: 24px; border-radius: 16px; max-width: 500px; box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04); }
        
        /* Animaciones Chivas */
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(15px); }
            to { opacity: 1; transform: translateY(0); }
        }
        .animate-fade-in { animation: fadeIn 0.6s ease-out forwards; }
        
        .row-hover:hover {
            transform: scale(1.01);
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.05);
            z-index: 10;
            position: relative;
            background-color: #ffffff;
        }
        
        @keyframes pulse-subtle {
            0%, 100% { transform: scale(1); }
            50% { transform: scale(1.05); }
        }
        .icon-pulse:hover i { animation: pulse-subtle 1s infinite; }
    </style>
</head>
<body class="text-slate-800 antialiased min-h-screen flex flex-col items-center py-8 px-4">

    <div class="w-full max-w-7xl space-y-6 animate-fade-in">
        
        <div class="flex flex-col md:flex-row justify-between items-center glass p-5 rounded-2xl shadow-sm hover:shadow-md transition-all">
            <div class="flex items-center gap-4">
                <div class="bg-indigo-600 p-3 rounded-xl text-white shadow-lg shadow-indigo-200 icon-pulse">
                    <i class="fa-solid fa-server text-xl"></i>
                </div>
                <div>
                    <h1 class="text-2xl font-bold text-slate-800 tracking-tight">Biblioteca Local Server</h1>
                    <p class="text-sm text-slate-500 font-medium">PostgreSQL &middot; Sincronización en tiempo real</p>
                </div>
            </div>
            <div class="mt-4 md:mt-0 flex gap-3">
                <button onclick="openCategoriasModal()" class="inline-flex items-center gap-2 bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 px-4 py-2.5 rounded-xl font-medium transition-all shadow-sm hover:shadow active:scale-95">
                    <i class="fa-solid fa-tags text-indigo-500"></i> Categorías
                </button>
                <a href="{{ url_for('export_excel') }}" class="inline-flex items-center gap-2 bg-emerald-600 hover:bg-emerald-500 text-white px-5 py-2.5 rounded-xl font-medium transition-all shadow-sm shadow-emerald-200 hover:shadow-emerald-300 hover:-translate-y-0.5 active:translate-y-0 active:scale-95">
                    <i class="fa-solid fa-file-excel"></i> Exportar
                </a>
            </div>
        </div>

        {% with messages = get_flashed_messages(with_categories=true) %}
          {% if messages %}
            {% for category, message in messages %}
              <div class="p-4 rounded-xl text-sm font-medium animate-fade-in {% if category == 'error' %}bg-rose-50 text-rose-600 border border-rose-200{% else %}bg-emerald-50 text-emerald-600 border border-emerald-200{% endif %} flex justify-between items-center shadow-sm">
                  <span>{{ message }}</span>
                  <button onclick="this.parentElement.style.display='none'"><i class="fa-solid fa-times"></i></button>
              </div>
            {% endfor %}
          {% endif %}
        {% endwith %}

        <div class="grid grid-cols-1 xl:grid-cols-4 gap-6">
            
            <div class="xl:col-span-1 glass p-6 rounded-2xl shadow-sm h-fit hover:shadow-md transition-all">
                <h2 class="text-lg font-bold mb-5 text-slate-800 flex items-center gap-2 border-b border-slate-100 pb-3" id="formTitle">
                    <i class="fa-solid fa-book-medical text-indigo-500"></i> Registrar Libro
                </h2>
                
                <form action="{{ url_for('save_book') }}" method="POST" class="space-y-4" id="bookForm">
                    <input type="hidden" name="action_type" id="action_type" value="create">
                    <input type="hidden" name="original_codigo" id="original_codigo" value="">
                    
                    <div>
                        <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Código</label>
                        <input type="text" name="codigo" id="form_codigo" value="" readonly class="w-full bg-slate-50 border border-slate-200 text-slate-600 text-sm rounded-lg focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 cursor-not-allowed font-mono font-bold">
                        <p class="text-xs text-slate-400 mt-1" id="codigo_help">Autogenerado por categoría</p>
                    </div>
                    <div>
                        <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Título</label>
                        <input type="text" name="titulo" id="form_titulo" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 transition-all outline-none hover:border-indigo-300" placeholder="Título del libro">
                    </div>
                    <div>
                        <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Autor</label>
                        <input type="text" name="autor" id="form_autor" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 transition-all outline-none hover:border-indigo-300" placeholder="Nombre del autor">
                    </div>
                    
                    <div class="grid grid-cols-2 gap-4">
                        <div class="col-span-2">
                            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Categoría</label>
                            <select name="categoria_id" id="form_categoria_id" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 transition-all outline-none hover:border-indigo-300 cursor-pointer">
                                {% for cat in categorias %}
                                    <option value="{{ cat.id }}">{{ cat.nombre }}</option>
                                {% endfor %}
                            </select>
                        </div>
                    </div>

                    <div class="grid grid-cols-2 gap-4">
                        <div>
                            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Estado</label>
                            <select name="estado" id="form_estado" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 transition-all outline-none hover:border-indigo-300 cursor-pointer">
                                <option value="Nuevo">Nuevo</option>
                                <option value="Excelente">Excelente</option>
                                <option value="Usado">Usado</option>
                                <option value="Mal Estado">Mal Estado</option>
                            </select>
                        </div>
                        <div>
                            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Ubicación</label>
                            <input type="text" name="ubicacion" id="form_ubicacion" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 transition-all outline-none hover:border-indigo-300" placeholder="Ej: Estante A">
                        </div>
                    </div>

                    <div class="grid grid-cols-2 gap-4">
                        <div>
                            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Cantidad de Copias a Registrar (Lote)</label>
                            <input type="number" name="cantidad" id="form_cantidad" min="1" value="1" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 transition-all outline-none hover:border-indigo-300">
                        </div>
                        <div>
                            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Precio Unit.</label>
                            <div class="relative">
                                <div class="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none">
                                    <span class="text-slate-400 text-sm font-medium">$</span>
                                </div>
                                <input type="number" name="precio_unitario" id="form_precio_unitario" step="0.01" min="0" value="0.00" required class="w-full bg-white border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 pl-7 transition-all outline-none hover:border-indigo-300">
                            </div>
                        </div>
                    </div>
                    
                    <div class="pt-2 flex gap-2">
                        <button type="submit" id="btnSubmit" class="flex-1 text-white bg-indigo-600 hover:bg-indigo-700 focus:ring-4 focus:ring-indigo-200 font-medium rounded-xl text-sm px-4 py-3 text-center transition-all shadow-md hover:shadow-lg active:scale-95 icon-pulse">
                            Guardar Libro
                        </button>
                        <button type="button" id="btnCancel" onclick="resetForm()" class="hidden bg-white border border-slate-200 text-slate-600 hover:bg-slate-50 font-medium rounded-xl text-sm px-4 py-3 text-center transition-all hover:shadow active:scale-95">
                            Cancelar
                        </button>
                    </div>
                </form>
            </div>

            <div class="xl:col-span-3 glass p-6 rounded-2xl shadow-sm flex flex-col h-[750px] hover:shadow-md transition-all">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-5 gap-4">
                    <h2 class="text-lg font-bold text-slate-800 flex items-center gap-2">
                        <i class="fa-solid fa-list-ul text-slate-400"></i> Inventario Global
                        <span class="bg-indigo-50 text-indigo-600 text-xs py-1 px-2.5 rounded-full ml-2 font-bold">{{ libros|length }}</span>
                    </h2>
                    <div class="relative w-full sm:w-80 group">
                        <div class="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none transition-colors group-focus-within:text-indigo-500">
                            <i class="fa-solid fa-search text-slate-400 group-focus-within:text-indigo-500 transition-colors"></i>
                        </div>
                        <input type="text" id="searchInput" onkeyup="filterTable()" class="w-full bg-white border border-slate-200 text-slate-800 text-sm rounded-full focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 pl-10 transition-all outline-none shadow-sm hover:border-indigo-300" placeholder="Buscar título, autor, código, categoría...">
                    </div>
                </div>

                <div class="overflow-y-auto flex-grow rounded-xl border border-slate-200 bg-white shadow-inner">
                    <table class="w-full text-sm text-left text-slate-600" id="booksTable">
                        <thead class="text-xs text-slate-500 uppercase bg-slate-50 sticky top-0 z-10 border-b border-slate-200 shadow-sm">
                            <tr>
                                <th scope="col" class="px-4 py-3 font-semibold">Cód.</th>
                                <th scope="col" class="px-4 py-3 font-semibold">Libro</th>
                                <th scope="col" class="px-4 py-3 font-semibold">Categoría / Ubic.</th>
                                <th scope="col" class="px-4 py-3 font-semibold text-center">Estado</th>
                                <th scope="col" class="px-4 py-3 font-semibold text-center">Cant.</th>
                                <th scope="col" class="px-4 py-3 font-semibold text-right">Precio</th>
                                <th scope="col" class="px-4 py-3 font-semibold text-center">Acciones</th>
                            </tr>
                        </thead>
                        <tbody class="divide-y divide-slate-100">
                            {% for libro in libros %}
                            <tr class="transition-all duration-200 row-hover group cursor-default">
                                <td class="px-4 py-3 font-mono font-medium text-indigo-600 search-codigo">{{ libro.codigo }}</td>
                                <td class="px-4 py-3">
                                    <div class="font-bold text-slate-800 search-titulo group-hover:text-indigo-700 transition-colors">{{ libro.titulo }}</div>
                                    <div class="text-xs text-slate-500 search-autor">{{ libro.autor }}</div>
                                </td>
                                <td class="px-4 py-3">
                                    <div class="inline-block bg-slate-100 text-slate-700 text-[11px] font-bold px-2 py-0.5 rounded border border-slate-200 mb-1 search-categoria">{{ libro.categoria_nombre }}</div>
                                    <div class="text-xs text-slate-500"><i class="fa-solid fa-map-pin text-slate-400 mr-1"></i>{{ libro.ubicacion }}</div>
                                </td>
                                <td class="px-4 py-3 text-center">
                                    {% if libro.estado == 'Nuevo' %}
                                        <span class="bg-emerald-50 text-emerald-600 text-xs font-semibold px-2 py-1 rounded-full border border-emerald-100"><i class="fa-solid fa-star mr-1 text-[10px]"></i>Nuevo</span>
                                    {% elif libro.estado == 'Excelente' %}
                                        <span class="bg-blue-50 text-blue-600 text-xs font-semibold px-2 py-1 rounded-full border border-blue-100">Excelente</span>
                                    {% elif libro.estado == 'Usado' %}
                                        <span class="bg-amber-50 text-amber-600 text-xs font-semibold px-2 py-1 rounded-full border border-amber-100">Usado</span>
                                    {% else %}
                                        <span class="bg-rose-50 text-rose-600 text-xs font-semibold px-2 py-1 rounded-full border border-rose-100">Mal Estado</span>
                                    {% endif %}
                                </td>
                                <td class="px-4 py-3 text-center font-bold text-slate-700">{{ libro.cantidad }}</td>
                                <td class="px-4 py-3 text-right font-medium text-slate-700">${{ "%.2f"|format(libro.precio_unitario) }}</td>
                                <td class="px-4 py-3 text-center">
                                    <div class="flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                                        <button onclick='editBook({{ libro.codigo|tojson }}, {{ libro.titulo|tojson }}, {{ libro.autor|tojson }}, {{ libro.categoria_id|tojson }}, {{ libro.estado|tojson }}, {{ libro.ubicacion|tojson }}, {{ libro.cantidad|tojson }}, {{ libro.precio_unitario|tojson }})' class="text-indigo-500 hover:text-white hover:bg-indigo-500 p-2 rounded-lg transition-colors shadow-sm" title="Editar">
                                            <i class="fa-solid fa-pen-to-square"></i>
                                        </button>
                                        <form action="{{ url_for('delete_book', codigo=libro.codigo) }}" method="POST" class="inline" onsubmit="return confirm('¿Estás seguro de eliminar este libro? Esta acción no se puede deshacer.');">
                                            <button type="submit" class="text-rose-500 hover:text-white hover:bg-rose-500 p-2 rounded-lg transition-colors shadow-sm" title="Eliminar">
                                                <i class="fa-solid fa-trash-can"></i>
                                            </button>
                                        </form>
                                    </div>
                                </td>
                            </tr>
                            {% else %}
                            <tr>
                                <td colspan="7" class="px-4 py-16 text-center">
                                    <div class="flex flex-col items-center justify-center text-slate-400 animate-fade-in">
                                        <i class="fa-solid fa-boxes-stacked text-5xl mb-4 text-slate-300"></i>
                                        <p class="text-lg font-semibold text-slate-500">Aún no hay libros</p>
                                        <p class="text-sm mt-1">Registra el primer libro para comenzar a poblar la base de datos.</p>
                                    </div>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>

    <div id="categoriasModal" class="modal">
        <div class="modal-content animate-fade-in">
            <div class="flex justify-between items-center mb-4">
                <h3 class="text-lg font-bold text-slate-800"><i class="fa-solid fa-tags text-indigo-500 mr-2"></i>Gestión de Categorías</h3>
                <button onclick="closeCategoriasModal()" class="text-slate-400 hover:text-slate-600 hover:rotate-90 transition-all duration-300"><i class="fa-solid fa-times text-xl"></i></button>
            </div>
            
            <form action="{{ url_for('add_categoria') }}" method="POST" class="flex gap-2 mb-6">
                <input type="text" name="nombre_categoria" required placeholder="Nombre de la nueva categoría..." class="flex-1 bg-slate-50 border border-slate-200 text-slate-900 text-sm rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 block p-2.5 outline-none transition-all">
                <button type="submit" class="text-white bg-indigo-600 hover:bg-indigo-700 font-medium rounded-lg text-sm px-4 py-2 transition-all hover:shadow-md active:scale-95">
                     Añadir
                </button>
            </form>

            <div class="max-h-64 overflow-y-auto border border-slate-200 rounded-lg shadow-inner">
                <table class="w-full text-sm text-left text-slate-600">
                    <thead class="text-xs text-slate-500 uppercase bg-slate-50 sticky top-0 border-b border-slate-200">
                        <tr>
                            <th class="px-4 py-3 font-semibold">ID</th>
                            <th class="px-4 py-3 font-semibold">Nombre</th>
                            <th class="px-4 py-3 font-semibold text-right">Acción</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-100">
                        {% for cat in categorias %}
                        <tr class="hover:bg-slate-50 transition-colors group">
                            <td class="px-4 py-3 text-slate-400 font-mono">{{ cat.id }}</td>
                            <td class="px-4 py-3 font-medium text-slate-700 group-hover:text-indigo-600 transition-colors">{{ cat.nombre }}</td>
                            <td class="px-4 py-3 text-right">
                                <form action="{{ url_for('delete_categoria', id=cat.id) }}" method="POST" class="inline" onsubmit="return confirm('¿Eliminar esta categoría? (La acción fallará si hay libros que la usen)');">
                                    <button type="submit" class="text-rose-400 hover:text-rose-600 bg-rose-50 hover:bg-rose-100 p-2 rounded transition-all opacity-0 group-hover:opacity-100"><i class="fa-solid fa-trash text-xs"></i></button>
                                </form>
                            </td>
                        </tr>
                        {% else %}
                        <tr><td colspan="3" class="px-4 py-4 text-center text-slate-400">Sin categorías</td></tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const categoryNextNums = {{ next_codes|tojson }};
        const categoryNames = {
            {% for cat in categorias %}
                "{{ cat.id }}": {{ cat.nombre|tojson }},
            {% endfor %}
        };

        function updateCode() {
            let select = document.getElementById("form_categoria_id");
            if (!select || select.value === "") return;
            
            let actionType = document.getElementById('action_type').value;
            if (actionType !== 'create') return;
            
            let catId = select.value;
            let catName = categoryNames[catId] || "";
            // Alternativa a replace sin usar barras invertidas para evitar errores en Jinja2
            let cleanCatName = catName.split(' ').join('');
            let nextNum = categoryNextNums[catId] || 1;
            
            let numFormatted = nextNum.toString().padStart(3, '0');
            let newCode = "10683" + cleanCatName + numFormatted;
            
            document.getElementById("form_codigo").value = newCode;
            document.getElementById('codigo_help').innerText = "Autogenerado. El código guardará de forma secuencial (Ej: si pones 5 copias, se crearán los siguientes 5 códigos automáticamente a partir de este).";
        }

        document.addEventListener("DOMContentLoaded", function() {
            let catSelect = document.getElementById("form_categoria_id");
            if (catSelect) {
                catSelect.addEventListener("change", updateCode);
                updateCode();
            }
        });

        // Búsqueda en tiempo real
        function filterTable() {
            let input = document.getElementById("searchInput");
            let filter = input.value.toUpperCase();
            let table = document.getElementById("booksTable");
            let tr = table.getElementsByTagName("tr");

            for (let i = 1; i < tr.length; i++) { 
                let tdCodigo = tr[i].getElementsByClassName("search-codigo")[0];
                let tdTitle = tr[i].getElementsByClassName("search-titulo")[0];
                let tdAuthor = tr[i].getElementsByClassName("search-autor")[0];
                let tdCategory = tr[i].getElementsByClassName("search-categoria")[0];
                
                if (tdTitle || tdAuthor || tdCategory || tdCodigo) {
                    let txtTitle = tdTitle.textContent || tdTitle.innerText;
                    let txtAuthor = tdAuthor.textContent || tdAuthor.innerText;
                    let txtCategory = tdCategory.textContent || tdCategory.innerText;
                    let txtCodigo = tdCodigo.textContent || tdCodigo.innerText;
                    
                    if (txtTitle.toUpperCase().indexOf(filter) > -1 || 
                        txtAuthor.toUpperCase().indexOf(filter) > -1 ||
                        txtCategory.toUpperCase().indexOf(filter) > -1 ||
                        txtCodigo.toUpperCase().indexOf(filter) > -1) {
                        tr[i].style.display = "";
                    } else {
                        tr[i].style.display = "none";
                    }
                }       
            }
        }

        // Cargar datos al formulario para editar
        function editBook(codigo, titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario) {
            document.getElementById('action_type').value = 'update';
            document.getElementById('original_codigo').value = codigo;
            
            document.getElementById('form_codigo').value = codigo;
            document.getElementById('codigo_help').innerText = "Editando registro...";
            
            document.getElementById('form_titulo').value = titulo;
            document.getElementById('form_autor').value = autor;
            document.getElementById('form_categoria_id').value = categoria_id;
            document.getElementById('form_estado').value = estado;
            document.getElementById('form_ubicacion').value = ubicacion;
            document.getElementById('form_cantidad').value = cantidad;
            document.getElementById('form_precio_unitario').value = parseFloat(precio_unitario).toFixed(2);
            
            document.getElementById('formTitle').innerHTML = '<i class="fa-solid fa-pen text-amber-500"></i> Editar Libro';
            let btnSubmit = document.getElementById('btnSubmit');
            btnSubmit.innerHTML = '<i class="fa-solid fa-rotate mr-1"></i> Actualizar';
            btnSubmit.className = "flex-1 text-white bg-amber-500 hover:bg-amber-600 focus:ring-4 focus:ring-amber-200 font-medium rounded-xl text-sm px-4 py-3 text-center transition-all shadow-md hover:shadow-lg active:scale-95";
            
            document.getElementById('btnCancel').classList.remove('hidden');
            
            // Subir al top suavemente al editar
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }

        // Limpiar y resetear el formulario a modo creación
        function resetForm() {
            document.getElementById('bookForm').reset();
            document.getElementById('action_type').value = 'create';
            document.getElementById('original_codigo').value = '';
            
            updateCode(); // Generar código basado en la categoría seleccionada
            
            document.getElementById('formTitle').innerHTML = '<i class="fa-solid fa-book-medical text-indigo-500"></i> Registrar Libro';
            let btnSubmit = document.getElementById('btnSubmit');
            btnSubmit.innerHTML = 'Guardar Libro';
            btnSubmit.className = "flex-1 text-white bg-indigo-600 hover:bg-indigo-700 focus:ring-4 focus:ring-indigo-200 font-medium rounded-xl text-sm px-4 py-3 text-center transition-all shadow-md hover:shadow-lg active:scale-95 icon-pulse";
            
            document.getElementById('btnCancel').classList.add('hidden');
        }

        // Manejo del Modal de Categorías
        function openCategoriasModal() {
            document.getElementById('categoriasModal').style.display = "block";
        }
        function closeCategoriasModal() {
            document.getElementById('categoriasModal').style.display = "none";
        }
        window.onclick = function(event) {
            let modal = document.getElementById('categoriasModal');
            if (event.target == modal) {
                modal.style.display = "none";
            }
        }
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    conn = get_db_connection()
    if not conn:
        return """
        <div style="font-family: sans-serif; text-align: center; margin-top: 50px;">
            <h2 style="color: red;">Error crítico: No se puede conectar a PostgreSQL.</h2>
            <p>Por favor verifica que el servicio de PostgreSQL esté en ejecución y que las credenciales en app.py (DB_USER, DB_PASSWORD, DB_NAME) sean correctas.</p>
        </div>
        """, 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    # Obtener todas las categorías
    cur.execute('SELECT * FROM categorias ORDER BY nombre ASC')
    categorias = cur.fetchall()
    
    # Obtener todos los libros unidos con el nombre de su categoría
    # Se ordena de forma descendente para ver los más recientes primero
    cur.execute('''
        SELECT l.*, c.nombre as categoria_nombre 
        FROM libros l 
        LEFT JOIN categorias c ON l.categoria_id = c.id 
        ORDER BY l.codigo DESC
    ''')
    libros = cur.fetchall()
    
    cur.close()
    conn.close()
    
    next_codes = get_next_codes_by_category()
    
    return render_template_string(HTML_TEMPLATE, libros=libros, categorias=categorias, next_codes=next_codes)

@app.route('/save_book', methods=['POST'])
def save_book():
    action_type = request.form.get('action_type', 'create')
    codigo = request.form.get('codigo')
    original_codigo = request.form.get('original_codigo')
    titulo = request.form.get('titulo')
    autor = request.form.get('autor')
    categoria_id = request.form.get('categoria_id')
    estado = request.form.get('estado')
    ubicacion = request.form.get('ubicacion')
    
    try:
        cantidad = int(request.form.get('cantidad', 1))
        precio_unitario = float(request.form.get('precio_unitario', 0.0))
    except ValueError:
        flash("Error: Cantidad o precio unitario inválidos", "error")
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    if not conn:
        flash("Error de conexión a la base de datos", "error")
        return redirect(url_for('index'))
        
    cur = conn.cursor()
    
    try:
        if action_type == 'create':
            cat_id = int(categoria_id)
            cur.execute("SELECT nombre FROM categorias WHERE id = %s", (cat_id,))
            cat_row = cur.fetchone()
            if not cat_row:
                flash("Error: Categoría no encontrada.", "error")
                return redirect(url_for('index'))
                
            cat_name_clean = cat_row[0].replace(" ", "")
            libros_registrados = 0
            
            # Calculamos la base una vez fuera del loop
            next_codes = get_next_codes_by_category()
            next_num = next_codes.get(cat_id, 1)
            
            for _ in range(cantidad):
                inserted = False
                while not inserted:
                    nuevo_codigo = f"10683{cat_name_clean}{next_num:03d}"
                    try:
                        cur.execute('''
                            INSERT INTO libros (codigo, titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ''', (nuevo_codigo, titulo, autor, categoria_id, estado, ubicacion, 1, precio_unitario))
                        conn.commit() # Aseguramos el insert de este libro individual
                        next_num += 1
                        inserted = True
                        libros_registrados += 1
                    except psycopg2.IntegrityError:
                        conn.rollback() # Revertimos solo el insert fallido
                        # Si colisionó, recalculamos el siguiente número real
                        temp_next = get_next_codes_by_category()
                        next_num = temp_next.get(cat_id, 1)
                        
            if libros_registrados == 1:
                flash("1 libro registrado exitosamente.", "success")
            else:
                flash(f"{libros_registrados} copias registradas exitosamente de forma secuencial.", "success")
            
        elif action_type == 'update':
            # Actualizar registro existente
            cur.execute('''
                UPDATE libros 
                SET titulo = %s, autor = %s, categoria_id = %s, estado = %s, 
                    ubicacion = %s, cantidad = %s, precio_unitario = %s
                WHERE codigo = %s
            ''', (titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario, original_codigo))
            flash("Libro actualizado correctamente", "success")
            
        conn.commit()
    except Exception as e:
        conn.rollback()
        flash(f"Error al guardar: {str(e)}", "error")
    finally:
        cur.close()
        conn.close()
        
    return redirect(url_for('index'))

@app.route('/delete_book/<codigo>', methods=['POST'])
def delete_book(codigo):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM libros WHERE codigo = %s", (codigo,))
        conn.commit()
        flash("Libro eliminado correctamente", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error al eliminar: {str(e)}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for('index'))

@app.route('/add_categoria', methods=['POST'])
def add_categoria():
    nombre = request.form.get('nombre_categoria')
    if nombre:
        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO categorias (nombre) VALUES (%s)", (nombre.strip(),))
            conn.commit()
            flash("Categoría agregada exitosamente", "success")
        except Exception as e:
            conn.rollback()
            flash("Error: Es posible que la categoría ya exista", "error")
        finally:
            cur.close()
            conn.close()
    return redirect(url_for('index'))

@app.route('/delete_categoria/<int:id>', methods=['POST'])
def delete_categoria(id):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM categorias WHERE id = %s", (id,))
        conn.commit()
        flash("Categoría eliminada", "success")
    except psycopg2.errors.ForeignKeyViolation:
        conn.rollback()
        flash("Error: No puedes eliminar una categoría que está siendo usada por uno o más libros.", "error")
    except Exception as e:
        conn.rollback()
        flash(f"Error al eliminar categoría: {str(e)}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for('index'))

@app.route('/exportar')
def export_excel():
    conn = get_db_connection()
    if not conn:
        flash("Error de conexión a la base de datos al exportar", "error")
        return redirect(url_for('index'))
        
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('''
        SELECT l.codigo, l.titulo, l.autor, c.nombre as categoria, 
               l.estado, l.ubicacion, l.cantidad, l.precio_unitario,
               (l.cantidad * l.precio_unitario) as total_inversion
        FROM libros l 
        LEFT JOIN categorias c ON l.categoria_id = c.id 
        ORDER BY l.codigo ASC
    ''')
    libros = cur.fetchall()
    cur.close()
    conn.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Inventario Biblioteca"

    # Encabezados
    headers = ['Código', 'Título', 'Autor', 'Categoría', 'Estado', 'Ubicación', 'Cantidad', 'Precio Unitario', 'Inversión Total']
    ws.append(headers)

    # Estilos chivos para el Excel
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
    currency_format = '$#,##0.00'

    for col in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')

    # Datos
    for i, libro in enumerate(libros, start=2):
        ws.cell(row=i, column=1, value=libro['codigo'])
        ws.cell(row=i, column=2, value=libro['titulo'])
        ws.cell(row=i, column=3, value=libro['autor'])
        ws.cell(row=i, column=4, value=libro['categoria'])
        ws.cell(row=i, column=5, value=libro['estado'])
        ws.cell(row=i, column=6, value=libro['ubicacion'])
        
        c_cant = ws.cell(row=i, column=7, value=libro['cantidad'])
        c_cant.alignment = Alignment(horizontal='center')
        
        c_precio = ws.cell(row=i, column=8, value=libro['precio_unitario'])
        c_precio.number_format = currency_format
        
        c_total = ws.cell(row=i, column=9, value=libro['total_inversion'])
        c_total.number_format = currency_format

        # Patrón Zebra (filas intercaladas grises y blancas)
        if i % 2 == 0:
            fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
            for col in range(1, len(headers) + 1):
                ws.cell(row=i, column=col).fill = fill

    # Autoajustar columnas
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column].width = adjusted_width

    # Bordes para todo
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
        for cell in row:
            cell.border = border

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return send_file(
        output,
        as_attachment=True,
        download_name="Inventario_Biblioteca_Pestalozzi.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

if __name__ == '__main__':
    init_db()
    # Expuesto en red local
    app.run(host='0.0.0.0', port=5000, debug=True)