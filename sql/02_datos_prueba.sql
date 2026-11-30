-- ============================================================
-- DATOS DE PRUEBA (SOLO DESARROLLO)
-- Usuarios, academias, materias, seriación, grupos y guías de ejemplo,
-- más las pruebas de permisos al final. NO cargar en el servidor real.
-- Requiere haber ejecutado antes 01_esquema.sql.
-- Las contraseñas se asignan con: python scripts/cargar_demo.py
-- ============================================================
SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci;
USE planes_trabajo_db;

INSERT INTO usuarios (nombre, apellido_paterno, apellido_materno, clave_profesor, email, password_hash, rol_id)
SELECT x.nombre, x.ap, x.am, x.clave, x.email, 'REEMPLAZAR_CON_HASH_BCRYPT', r.id
FROM (
    SELECT 'Juan' AS nombre, 'Pérez' AS ap, 'López' AS am, 'P-1001' AS clave, 'juan@universidad.edu' AS email, 'maestro' AS rol
    UNION ALL SELECT 'Laura', 'Gómez', 'Ríos', 'P-1002', 'laura@universidad.edu', 'maestro'
    UNION ALL SELECT 'Carlos', 'Ruiz', NULL, 'P-1003', 'carlos@universidad.edu', 'maestro'
    UNION ALL SELECT 'María', 'Torres', 'Vega', 'P-1004', 'maria@universidad.edu', 'maestro'
    UNION ALL SELECT 'Sofía', 'Méndez', NULL, 'P-1005', 'sofia@universidad.edu', 'maestro'
    UNION ALL SELECT 'Pedro', 'Salas', 'Núñez', 'P-1006', 'pedro@universidad.edu', 'maestro'
    UNION ALL SELECT 'Ana', 'Castillo', NULL, 'P-2001', 'coordinador@universidad.edu', 'coordinador'
    UNION ALL SELECT 'Roberto', 'Lara', NULL, 'P-2002', 'coordinador.mec@universidad.edu', 'coordinador'
    UNION ALL SELECT 'Elena', 'Ortiz', NULL, 'P-2003', 'coordinador.ele@universidad.edu', 'coordinador'
    UNION ALL SELECT 'Jorge', 'Herrera', NULL, 'P-3001', 'jefe.cb@universidad.edu', 'jefe_academia'
    UNION ALL SELECT 'Patricia', 'Navarro', NULL, 'P-3002', 'jefe.pro@universidad.edu', 'jefe_academia'
    UNION ALL SELECT 'Admin', 'Sistema', NULL, NULL, 'admin@universidad.edu', 'admin'
    UNION ALL SELECT 'Superadmin', 'Sistema', NULL, NULL, 'superadmin@universidad.edu', 'superadmin'
) x
JOIN roles r ON r.nombre = x.rol;

INSERT INTO periodos (nombre, fecha_inicio, fecha_fin, activo) VALUES
('Primavera 2026', '2026-01-15', '2026-06-15', FALSE),
('Otoño 2026', '2026-08-10', '2026-12-15', TRUE),
('Primavera 2027', '2027-01-14', '2027-06-14', TRUE),
('Otoño 2027', '2027-08-09', '2027-12-14', TRUE);

INSERT INTO academias (clave, nombre) VALUES
('CB', 'Ciencias Básicas'),
('PRO', 'Programación y Software'),
('ELE', 'Electrónica'),
('HUM', 'Humanidades');

INSERT INTO coordinaciones (clave, nombre) VALUES
('SIS', 'Coordinación de Sistemas Computacionales'),
('MEC', 'Coordinación de Mecatrónica'),
('ELE', 'Coordinación de Electrónica');

INSERT INTO carreras (clave, nombre, coordinacion_id)
SELECT x.clave, x.nombre, c.id
FROM (
    SELECT 'ISC' AS clave, 'Ingeniería en Sistemas Computacionales' AS nombre, 'SIS' AS coord
    UNION ALL SELECT 'IMT', 'Ingeniería Mecatrónica', 'MEC'
    UNION ALL SELECT 'IE', 'Ingeniería Electrónica', 'ELE'
) x JOIN coordinaciones c ON c.clave = x.coord;

INSERT INTO materias (clave, nombre, descripcion, coordinacion_id, academia_id, creditos, horas_teoria, horas_practica)
SELECT x.clave, x.nombre, x.descr, c.id, a.id, x.creditos, x.ht, x.hp
FROM (
    SELECT 'FP101' AS clave, 'Fundamentos de Programación' AS nombre, 'Lógica, algoritmos y primeros programas en Python' AS descr, 'SIS' AS coord, 'PRO' AS acad, 8.0 AS creditos, 3 AS ht, 2 AS hp
    UNION ALL SELECT 'PA201', 'Programación Aplicada', 'Estructuras de datos y resolución de problemas', 'SIS', 'PRO', 8.0, 3, 2
    UNION ALL SELECT 'POO301', 'Programación Orientada a Objetos', 'Clases, herencia, polimorfismo y patrones básicos', 'SIS', 'PRO', 8.0, 3, 2
    UNION ALL SELECT '4788928', 'Programación Web', 'Programación Orientada a Python', 'SIS', 'PRO', 8.0, 3, 2
    UNION ALL SELECT 'CAL101', 'Cálculo Diferencial', NULL, 'MEC', 'CB', 6.0, 4, 1
    UNION ALL SELECT 'FIS101', 'Física I', NULL, 'MEC', 'CB', 6.0, 3, 2
    UNION ALL SELECT 'ETI101', 'Ética Profesional', NULL, 'ELE', 'HUM', 4.0, 2, 0
    UNION ALL SELECT 'CIR201', 'Circuitos Eléctricos', NULL, 'ELE', 'ELE', 8.0, 3, 2
) x
JOIN coordinaciones c ON c.clave = x.coord
JOIN academias a ON a.clave = x.acad;

-- Cadena de seriación: Fundamentos -> Aplicada -> POO -> Web
INSERT INTO materias_seriacion (materia_id, requisito_id)
SELECT m.id, r.id
FROM (
    SELECT 'PA201' AS materia, 'FP101' AS requisito
    UNION ALL SELECT 'POO301', 'PA201'
    UNION ALL SELECT '4788928', 'POO301'
    UNION ALL SELECT 'FIS101', 'CAL101'
) x
JOIN materias m ON m.clave = x.materia
JOIN materias r ON r.clave = x.requisito;

-- Las materias de programación están en ISC e IMT; ciencias básicas y
-- ética en las tres carreras; circuitos en IE e IMT.
INSERT INTO materias_carreras (materia_id, carrera_id, semestre_ideal)
SELECT m.id, c.id, x.semestre
FROM (
    SELECT 'FP101' AS materia, 'ISC' AS carrera, 1 AS semestre
    UNION ALL SELECT 'FP101', 'IMT', 1
    UNION ALL SELECT 'PA201', 'ISC', 2
    UNION ALL SELECT 'PA201', 'IMT', 2
    UNION ALL SELECT 'POO301', 'ISC', 3
    UNION ALL SELECT 'POO301', 'IMT', 3
    UNION ALL SELECT '4788928', 'ISC', 5
    UNION ALL SELECT '4788928', 'IMT', 5
    UNION ALL SELECT 'CAL101', 'ISC', 1
    UNION ALL SELECT 'CAL101', 'IMT', 1
    UNION ALL SELECT 'CAL101', 'IE', 1
    UNION ALL SELECT 'FIS101', 'IMT', 2
    UNION ALL SELECT 'FIS101', 'IE', 2
    UNION ALL SELECT 'ETI101', 'ISC', 6
    UNION ALL SELECT 'ETI101', 'IMT', 6
    UNION ALL SELECT 'ETI101', 'IE', 6
    UNION ALL SELECT 'CIR201', 'IE', 3
    UNION ALL SELECT 'CIR201', 'IMT', 4
) x
JOIN materias m ON m.clave = x.materia
JOIN carreras c ON c.clave = x.carrera;

INSERT INTO coordinadores_coordinaciones (usuario_id, coordinacion_id, asignado_por)
SELECT u.id, c.id, (SELECT id FROM usuarios WHERE email = 'superadmin@universidad.edu')
FROM (
    SELECT 'coordinador@universidad.edu' AS email, 'SIS' AS coord
    UNION ALL SELECT 'coordinador.mec@universidad.edu', 'MEC'
    UNION ALL SELECT 'coordinador.ele@universidad.edu', 'ELE'
) x
JOIN usuarios u ON u.email = x.email
JOIN coordinaciones c ON c.clave = x.coord;

INSERT INTO jefes_academia (usuario_id, academia_id, asignado_por)
SELECT u.id, a.id, (SELECT id FROM usuarios WHERE email = 'superadmin@universidad.edu')
FROM (
    SELECT 'jefe.cb@universidad.edu' AS email, 'CB' AS acad
    UNION ALL SELECT 'jefe.pro@universidad.edu', 'PRO'
) x
JOIN usuarios u ON u.email = x.email
JOIN academias a ON a.clave = x.acad;

INSERT INTO grupos (materia_id, periodo_id, nombre_grupo)
SELECT m.id, p.id, x.grupo
FROM (
    SELECT 'FP101' AS materia, 'Primavera 2026' AS periodo, 'A' AS grupo
    UNION ALL SELECT 'FP101', 'Otoño 2026', 'A'
    UNION ALL SELECT 'PA201', 'Otoño 2026', 'A'
    UNION ALL SELECT 'POO301', 'Otoño 2026', 'A'
    UNION ALL SELECT '4788928', 'Otoño 2026', 'A'
    UNION ALL SELECT 'CAL101', 'Otoño 2026', 'A'
    UNION ALL SELECT 'FIS101', 'Otoño 2026', 'A'
    UNION ALL SELECT 'ETI101', 'Otoño 2026', 'A'
    UNION ALL SELECT 'CIR201', 'Otoño 2026', 'A'
) x
JOIN materias m ON m.clave = x.materia
JOIN periodos p ON p.nombre = x.periodo;

INSERT INTO asignaciones_docentes (usuario_id, grupo_id, asignado_por)
SELECT u.id, g.id, (SELECT id FROM usuarios WHERE email = 'superadmin@universidad.edu')
FROM (
    SELECT 'laura@universidad.edu' AS email, 'FP101' AS materia, 'Primavera 2026' AS periodo
    UNION ALL SELECT 'laura@universidad.edu', 'FP101', 'Otoño 2026'
    UNION ALL SELECT 'juan@universidad.edu', 'PA201', 'Otoño 2026'
    UNION ALL SELECT 'carlos@universidad.edu', 'POO301', 'Otoño 2026'
    UNION ALL SELECT 'coordinador@universidad.edu', '4788928', 'Otoño 2026'
    UNION ALL SELECT 'maria@universidad.edu', 'CAL101', 'Otoño 2026'
    UNION ALL SELECT 'maria@universidad.edu', 'FIS101', 'Otoño 2026'
    UNION ALL SELECT 'sofia@universidad.edu', 'ETI101', 'Otoño 2026'
    UNION ALL SELECT 'pedro@universidad.edu', 'CIR201', 'Otoño 2026'
) x
JOIN usuarios u ON u.email = x.email
JOIN materias m ON m.clave = x.materia
JOIN periodos p ON p.nombre = x.periodo
JOIN grupos g ON g.materia_id = m.id AND g.periodo_id = p.id AND g.nombre_grupo = 'A';

-- Un plan vacío por asignación, con el periodo del grupo.
INSERT INTO planes_trabajo (asignacion_docente_id, periodo_id, contenido)
SELECT ad.id, g.periodo_id,
       JSON_OBJECT('objetivo_general', '', 'competencias', JSON_ARRAY(),
                   'unidades', JSON_ARRAY(), 'actividades', JSON_ARRAY(),
                   'examenes', JSON_ARRAY(), 'proyectos', JSON_ARRAY(),
                   'evaluacion', JSON_ARRAY(), 'bibliografia', JSON_ARRAY(),
                   'observaciones', '')
FROM asignaciones_docentes ad
JOIN grupos g ON g.id = ad.grupo_id;

-- ============================================================
-- 9. COMPROBACIÓN DE PERMISOS (cada renglón: esperado = resultado)
-- ============================================================
SET @plan_juan = (SELECT d.plan_id FROM v_planes_detalle d WHERE d.maestro_email = 'juan@universidad.edu');
SET @plan_carlos = (SELECT plan_id FROM v_planes_detalle WHERE materia_clave = 'POO301');
SET @plan_web = (SELECT plan_id FROM v_planes_detalle WHERE materia_clave = '4788928');
SET @plan_laura = (SELECT plan_id FROM v_planes_detalle WHERE materia_clave = 'FP101' AND periodo = 'Otoño 2026');
SET @plan_maria_cal = (SELECT d.plan_id FROM v_planes_detalle d
                        WHERE d.maestro_email = 'maria@universidad.edu' AND d.materia_clave = 'CAL101');

SELECT t.prueba, t.esperado, t.resultado,
       IF(t.esperado = t.resultado, 'OK', '*** FALLA ***') AS estado
FROM (
    SELECT 'juan edita su plan' AS prueba, 1 AS esperado,
           fn_puede_editar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'juan@universidad.edu')) AS resultado
    UNION ALL SELECT 'laura (materia anterior) ve plan de juan', 1,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'laura@universidad.edu'))
    UNION ALL SELECT 'laura NO edita plan de juan', 0,
           fn_puede_editar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'laura@universidad.edu'))
    UNION ALL SELECT 'carlos (materia siguiente) ve plan de juan', 1,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'carlos@universidad.edu'))
    UNION ALL SELECT 'laura (2 niveles antes) ve plan de carlos (POO)', 1,
           fn_puede_ver_plan(@plan_carlos, (SELECT id FROM usuarios WHERE email = 'laura@universidad.edu'))
    UNION ALL SELECT 'laura (3 niveles antes) ve Programación Web', 1,
           fn_puede_ver_plan(@plan_web, (SELECT id FROM usuarios WHERE email = 'laura@universidad.edu'))
    UNION ALL SELECT 'carlos (2 niveles después) ve Fundamentos', 1,
           fn_puede_ver_plan(@plan_laura, (SELECT id FROM usuarios WHERE email = 'carlos@universidad.edu'))
    UNION ALL SELECT 'maria (otra cadena) NO ve Fundamentos', 0,
           fn_puede_ver_plan(@plan_laura, (SELECT id FROM usuarios WHERE email = 'maria@universidad.edu'))
    UNION ALL SELECT 'maria (no seriada) NO ve plan de juan', 0,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'maria@universidad.edu'))
    UNION ALL SELECT 'coord SIS ve plan de juan', 1,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'coordinador@universidad.edu'))
    UNION ALL SELECT 'coord SIS NO edita plan de juan', 0,
           fn_puede_editar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'coordinador@universidad.edu'))
    UNION ALL SELECT 'coord SIS cierra plan de juan', 1,
           fn_puede_gestionar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'coordinador@universidad.edu'))
    UNION ALL SELECT 'coord MEC ve plan de juan (materia en IMT)', 1,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'coordinador.mec@universidad.edu'))
    UNION ALL SELECT 'coord MEC NO cierra plan de juan', 0,
           fn_puede_gestionar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'coordinador.mec@universidad.edu'))
    UNION ALL SELECT 'coord ELE NO ve plan de juan', 0,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'coordinador.ele@universidad.edu'))
    UNION ALL SELECT 'coord ELE ve Cálculo (está en IE)', 1,
           fn_puede_ver_plan(@plan_maria_cal, (SELECT id FROM usuarios WHERE email = 'coordinador.ele@universidad.edu'))
    UNION ALL SELECT 'jefe PRO ve plan de juan', 1,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'jefe.pro@universidad.edu'))
    UNION ALL SELECT 'jefe CB NO ve plan de juan', 0,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'jefe.cb@universidad.edu'))
    UNION ALL SELECT 'jefe CB ve Cálculo', 1,
           fn_puede_ver_plan(@plan_maria_cal, (SELECT id FROM usuarios WHERE email = 'jefe.cb@universidad.edu'))
    UNION ALL SELECT 'admin ve plan de juan', 1,
           fn_puede_ver_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'admin@universidad.edu'))
    UNION ALL SELECT 'admin NO edita plan de juan', 0,
           fn_puede_editar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'admin@universidad.edu'))
    UNION ALL SELECT 'admin cierra plan de juan', 1,
           fn_puede_gestionar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'admin@universidad.edu'))
    UNION ALL SELECT 'superadmin edita plan de juan', 1,
           fn_puede_editar_plan(@plan_juan, (SELECT id FROM usuarios WHERE email = 'superadmin@universidad.edu'))
) t;

SELECT plan_id, maestro, clave_profesor, materia, academia, coordinacion, periodo, estado
FROM v_planes_detalle ORDER BY plan_id;
