# 📚 Biblioteca Pestalozzi

**Biblioteca Pestalozzi** es un completo sistema de gestión bibliotecaria diseñado para facilitar y modernizar los procesos de administración de inventarios de libros, control de préstamos, y monitoreo de estadísticas para instituciones educativas.

## ✨ Características Principales

*   **📦 Gestión de Inventario**: Registro, actualización y control detallado del catálogo de libros (título, autor, categoría, cantidad, ubicación).
*   **🤝 Control de Préstamos**: Asignación de préstamos a estudiantes o profesores, fechas de devolución, y gestión de moras.
*   **📊 Reportes y Estadísticas**: Generación de reportes detallados y visualizaciones interactivas del estado de la biblioteca y métricas de lectura.
*   **📅 Calendario Interactivo**: Visualización de fechas límite de devolución y organización de eventos usando FullCalendar.
*   **🎯 Metas de Lectura**: Seguimiento y definición de objetivos para los lectores.
*   **📑 Exportación a Excel**: Capacidad de exportar datos clave de inventario y reportes en formato Excel de manera sencilla.

## 🛠️ Tecnologías Usadas

El proyecto está construido con un stack moderno y eficiente:

*   **Backend**: Python 3.14, Flask.
*   **Base de Datos**: PostgreSQL (mediante el driver `psycopg2`).
*   **Frontend**: HTML5, TailwindCSS para estilos, y JavaScript.
*   **Librerías de JS**: Chart.js (gráficos), FullCalendar (calendario).
*   **Otras dependencias**: `python-dotenv` (variables de entorno), `pandas` y `openpyxl` (exportación a Excel).

## 🚀 Guía de Instalación y Configuración (Local)

Sigue estos pasos para clonar y ejecutar el proyecto en tu máquina local.

### 1. Requisitos Previos

*   [Python 3.14](https://www.python.org/downloads/) (o superior).
*   [PostgreSQL](https://www.postgresql.org/download/) instalado y en ejecución.
*   Git.

### 2. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/biblioteca-pestalozzi.git
cd biblioteca-pestalozzi
```

### 3. Crear y activar un entorno virtual

En **Windows**:
```bash
python -m venv venv
venv\Scripts\activate
```

En **macOS / Linux**:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 5. Configurar variables de entorno

1.  Haz una copia del archivo `.env.example` y renómbralo a `.env`.
    ```bash
    cp .env.example .env
    ```
2.  Abre el archivo `.env` y configura tus credenciales locales de PostgreSQL (`DB_USER`, `DB_PASSWORD`, `DB_NAME`, etc.) y tu `SECRET_KEY`.

### 6. Configurar la base de datos

Asegúrate de crear la base de datos en PostgreSQL usando pgAdmin o psql:
```sql
CREATE DATABASE biblioteca_pestalozzi;
```

Para crear las tablas iniciales e inyectar el esquema, ejecuta el siguiente comando CLI que está configurado en Flask:
```bash
flask init-db
```

### 7. Ejecutar la aplicación

Una vez configurado todo, inicia el servidor de desarrollo:
```bash
flask run
```
O simplemente ejecutando:
```bash
python run.py
```

La aplicación estará disponible en `http://127.0.0.1:5000`.

## 🤝 Contribuciones

Si deseas colaborar, por favor crea un *fork* del repositorio, crea una nueva rama para tus cambios (`git checkout -b feature/nueva-funcionalidad`) y envía un *Pull Request*.
