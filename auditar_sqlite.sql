-- Consultas para auditar db.sqlite3 desde DBeaver.
SELECT name
FROM sqlite_master
WHERE type = 'table'
ORDER BY name;

PRAGMA table_info(core_libro);
PRAGMA table_info(core_usuario);
PRAGMA table_info(core_prestamo);

SELECT id, titulo, autor, isbn, disponible, ejemplares_total, activo
FROM core_libro
ORDER BY titulo;

SELECT id, nombre, correo, tipo, activo
FROM core_usuario
ORDER BY nombre;

SELECT id, libro_id, usuario_id, fecha_prestamo, fecha_limite,
       fecha_devolucion
FROM core_prestamo
ORDER BY id DESC;
