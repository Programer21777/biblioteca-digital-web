# Biblioteca Digital Web

Proyecto desarrollado con Django, SQLite y Django REST Framework. Incluye catálogo protegido, autenticación personalizada, panel de administración, CRUD REST de libros, préstamos, devoluciones, validaciones, historial y reportes.

## Instalación y ejecución

Desde PowerShell, dentro de la carpeta del proyecto:

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo_biblioteca
python manage.py runserver
```

Abrir `http://127.0.0.1:8000/`.

Credenciales preparadas para la demostración:

- Portal web: usuario `demo`, contraseña `Biblioteca2026!`
- Administrador: usuario `admin_biblioteca`, contraseña `AdminBiblioteca2026!`

## Rutas principales

- `/login/`: formulario personalizado de inicio de sesión.
- `/libros/`: catálogo protegido con `@login_required`.
- `/panel/`: acceso rápido a catálogo, API, reportes y administración.
- `/admin/`: altas visuales de libros, usuarios y préstamos.
- `/api/`: índice de servicios.
- `/api/libros/`: CRUD completo de libros para Postman.
- `/api/libros/disponibles/`: libros con ejemplares disponibles.
- `/api/usuarios/`: consulta y registro de usuarios de biblioteca.
- `/api/usuarios/activos/`: usuarios activos.
- `/api/prestamos/`: registro de préstamos.
- `/api/prestamos/<id>/devolver/`: devolución.
- `/api/transacciones/`: historial.
- `/api/reportes/resumen/`: indicadores generales.

## Reglas implementadas

- ISBN y correo únicos para evitar duplicados.
- No se presta un libro sin ejemplares disponibles.
- No se presta a usuarios inactivos.
- Máximo de tres préstamos activos por usuario.
- No se duplica un préstamo activo del mismo libro para el mismo usuario.
- La devolución repone automáticamente la disponibilidad.
- Un libro con historial no se elimina: la API responde `409 Conflict`.

## Pruebas

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

La suite contiene 13 pruebas Django. La colección de Postman contiene 18 solicitudes y 22 aserciones. Se ejecutó completa con Newman con cero fallos.

Importar en Postman:

- `postman/Biblioteca_Digital.postman_collection.json`
- `postman/Biblioteca_Local.postman_environment.json`
