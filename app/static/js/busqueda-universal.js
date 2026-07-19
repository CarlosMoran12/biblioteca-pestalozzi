// Búsqueda Universal - Sistema Biblioteca
class BusquedaUniversal {
    constructor() {
        this.input = document.getElementById('buscador-universal');
        this.resultadosDiv = document.getElementById('resultados-busqueda');
        this.timeout = null;

        if (this.input) {
            this.input.addEventListener('input', (e) => this.buscar(e.target.value));
            document.addEventListener('click', (e) => this.cerrarSiClickFuera(e));
        }
    }

    async buscar(termino) {
        // Limpiar búsqueda anterior
        if (this.timeout) clearTimeout(this.timeout);

        if (termino.length < 2) {
            this.ocultarResultados();
            return;
        }

        // Esperar 300ms después de dejar de escribir
        this.timeout = setTimeout(async () => {
            try {
                const response = await fetch(`/buscar?q=${encodeURIComponent(termino)}`);
                const datos = await response.json();
                this.mostrarResultados(datos);
            } catch (error) {
                console.error('Error en búsqueda:', error);
            }
        }, 300);
    }

    mostrarResultados(datos) {
        const totalResultados =
            (datos.usuarios?.length || 0) +
            (datos.libros?.length || 0) +
            (datos.prestamos?.length || 0) +
            (datos.categorias?.length || 0);

        if (totalResultados === 0) {
            this.resultadosDiv.innerHTML = `
                <div class="p-6 text-center text-slate-500">
                    <i class="fa-solid fa-magnifying-glass text-3xl mb-2"></i>
                    <p>No se encontraron resultados</p>
                </div>
            `;
            this.resultadosDiv.classList.remove('hidden');
            return;
        }

        let html = '<div class="max-h-96 overflow-y-auto">';

        // 1. Usuarios
        if (datos.usuarios && datos.usuarios.length > 0) {
            html += `
                <div class="p-3 bg-slate-50 border-b border-slate-200">
                    <h4 class="text-xs font-bold text-slate-600 uppercase">
                        👥 Usuarios (${datos.usuarios.length})
                    </h4>
                </div>
            `;
            datos.usuarios.forEach(u => {
                // ✅ CORREGIDO: Usa la ruta del expediente directamente
                html += `
                    <a href="/usuarios/expediente/${u.documento}"
                       class="block p-3 hover:bg-indigo-50 border-b border-slate-100 transition-colors">
                        <div class="flex items-center justify-between">
                            <div>
                                <p class="font-semibold text-slate-800">
                                    ${u.nombre} ${u.apellido}
                                </p>
                                <p class="text-xs text-slate-500">
                                    ${u.tipo_usuario} • ${u.documento}
                                </p>
                            </div>
                            ${u.correo ? `<i class="fa-solid fa-envelope text-slate-400"></i>` : ''}
                        </div>
                    </a>
                `;
            });
        }

        // 2. Libros
        if (datos.libros && datos.libros.length > 0) {
            html += `
                <div class="p-3 bg-slate-50 border-b border-slate-200 mt-2">
                    <h4 class="text-xs font-bold text-slate-600 uppercase">
                        📚 Libros (${datos.libros.length})
                    </h4>
                </div>
            `;
            datos.libros.forEach(l => {
                const colorEstado = l.estado_prestamo === 'Prestado' ? 'text-rose-600' : 'text-emerald-600';
                // ✅ CORREGIDO: Usa la ruta del expediente del libro
                html += `
                    <a href="/inventario/expediente/${l.codigo}"
                       class="block p-3 hover:bg-emerald-50 border-b border-slate-100 transition-colors">
                        <div class="flex items-start justify-between">
                            <div class="flex-1">
                                <p class="font-semibold text-slate-800">${l.titulo}</p>
                                <p class="text-xs text-slate-500">${l.autor} • ${l.categoria || 'Sin categoría'}</p>
                                <p class="text-xs text-slate-400 mt-1">Cód: ${l.codigo}</p>
                            </div>
                            <span class="text-xs font-bold ${colorEstado}">
                                ${l.estado_prestamo}
                            </span>
                        </div>
                    </a>
                `;
            });
        }

        // 3. Préstamos
        if (datos.prestamos && datos.prestamos.length > 0) {
            html += `
                <div class="p-3 bg-slate-50 border-b border-slate-200 mt-2">
                    <h4 class="text-xs font-bold text-slate-600 uppercase">
                        🔄 Préstamos (${datos.prestamos.length})
                    </h4>
                </div>
            `;
            datos.prestamos.forEach(p => {
                const estadoColor = p.estado === 'Activo' ? 'bg-blue-100 text-blue-700' : 'bg-slate-200 text-slate-700';
                html += `
                    <a href="/prestamos/historial" 
                       class="block p-3 hover:bg-purple-50 border-b border-slate-100 transition-colors">
                        <div class="flex items-start justify-between">
                            <div class="flex-1">
                                <p class="font-semibold text-slate-800">Préstamo #${p.id}</p>
                                <p class="text-xs text-slate-500">${p.nombre_usuario}</p>
                                <p class="text-xs text-slate-400 mt-1">
                                    ${p.total_libros} libro(s) • ${new Date(p.fecha_salida).toLocaleDateString()}
                                </p>
                            </div>
                            <span class="px-2 py-1 rounded-full text-xs font-bold ${estadoColor}">
                                ${p.estado}
                            </span>
                        </div>
                    </a>
                `;
            });
        }

        // 4. Categorías
        if (datos.categorias && datos.categorias.length > 0) {
            html += `
                <div class="p-3 bg-slate-50 border-b border-slate-200 mt-2">
                    <h4 class="text-xs font-bold text-slate-600 uppercase">
                        📖 Categorías (${datos.categorias.length})
                    </h4>
                </div>
            `;
            datos.categorias.forEach(c => {
                // ✅ CORREGIDO: Usa el parámetro de búsqueda 'q' que es más universal
                html += `
                    <a href="/inventario/?q=${encodeURIComponent(c.nombre)}" 
                       class="block p-3 hover:bg-amber-50 border-b border-slate-100 transition-colors">
                        <div class="flex items-center justify-between">
                            <div>
                                <p class="font-semibold text-slate-800">${c.nombre}</p>
                                <p class="text-xs text-slate-500">${c.total_libros} libros</p>
                            </div>
                            <i class="fa-solid fa-folder text-amber-400"></i>
                        </div>
                    </a>
                `;
            });
        }

        html += '</div>';
        this.resultadosDiv.innerHTML = html;
        this.resultadosDiv.classList.remove('hidden');
    }

    ocultarResultados() {
        if (this.resultadosDiv) {
            this.resultadosDiv.classList.add('hidden');
        }
    }

    cerrarSiClickFuera(event) {
        if (this.input && this.resultadosDiv &&
            !this.input.contains(event.target) &&
            !this.resultadosDiv.contains(event.target)) {
            this.ocultarResultados();
        }
    }
}

// Inicializar cuando el DOM esté listo
document.addEventListener('DOMContentLoaded', () => {
    new BusquedaUniversal();
});