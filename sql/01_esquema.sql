-- ============================================================
-- BASE DE DATOS: planes_trabajo_db  (versión 2)
-- Modelo para editar los planes / guías de estudio directamente en la
-- aplicación web. No se almacenan plantillas ni archivos.
-- Recomendado: MySQL 8.0.16 o superior.
--
-- CAMBIOS RESPECTO A LA VERSIÓN 1 (marcados con [v2] en el script):
--   * SET NAMES utf8mb4 para que los acentos se guarden bien desde la terminal.
--   * Nuevo catálogo ACADEMIAS (Ciencias Básicas, Humanidades, ...) y
--     materias.academia_id. Nueva tabla JEFES_ACADEMIA y rol jefe_academia.
--   * usuarios.clave_profesor (se muestra fija en el plan del maestro).
--   * planes_trabajo.periodo_id y versiones.periodo_id: periodo escolar que
--     el maestro elige en el formulario (lista de periodos, no texto libre).
--   * Reglas de acceso nuevas:
--       - Maestro: edita SOLO sus planes; ve (sin editar) los planes de las
--         materias seriadas inmediatamente antes y después de la suya.
--       - Coordinador: ve (sin editar) los planes de las materias de las
--         carreras de su coordinación. Puede cerrar/reabrir los de las
--         materias a cargo de su coordinación.
--       - Jefe de academia: ve (sin editar) los planes de las materias de
--         su academia.
--       - Admin: ve todos los planes y las estadísticas; no los edita.
--   * Funciones: fn_tiene_permiso, fn_puede_gestionar_plan (cerrar/reabrir).
--   * sp_guardar_plan recibe el periodo elegido.
--   * Comunicación: MENSAJES_DIRECTOS (chat) y FORO (temas, respuestas, votos).
--   * Datos de prueba ampliados (seriación, academias y varios usuarios).
--   [v2.1]
--   * usuarios.tema / color_personal / modo: apariencia que elige cada usuario.
--   * La seriación ahora abarca TODA la cadena (todas las materias anteriores
--     y posteriores), no solo la inmediata.
--
--   [v2.2]
--   * El script se separa en archivos:
--       00_reiniciar_desarrollo.sql  borra la base (SOLO desarrollo)
--       01_esquema.sql               estructura + roles y permisos (servidor real)
--       02_datos_prueba.sql          usuarios, materias y guías de ejemplo + pruebas
--   * Nueva tabla RECUPERACIONES_PASSWORD (enlaces para restablecer contraseña).
--
-- Este archivo NO borra nada: se puede ejecutar en el servidor real.
-- ============================================================
SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS planes_trabajo_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE planes_trabajo_db;

-- 1. SEGURIDAD Y USUARIOS
-- ============================================================

CREATE TABLE roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(50) NOT NULL UNIQUE,
    descripcion TEXT,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE permisos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    clave VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT
) ENGINE=InnoDB;

CREATE TABLE roles_permisos (
    rol_id INT NOT NULL,
    permiso_id INT NOT NULL,
    PRIMARY KEY (rol_id, permiso_id),
    CONSTRAINT fk_roles_permisos_rol
        FOREIGN KEY (rol_id) REFERENCES roles(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_roles_permisos_permiso
        FOREIGN KEY (permiso_id) REFERENCES permisos(id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    apellido_paterno VARCHAR(100) NOT NULL,
    apellido_materno VARCHAR(100) NULL,
    clave_profesor VARCHAR(30) NULL UNIQUE,          -- [v2] número/clave de empleado
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    rol_id INT NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    tema VARCHAR(20) NOT NULL DEFAULT 'ibero',           -- [v2.1] tema de color elegido
    color_personal CHAR(7) NULL,                         -- [v2.1] #RRGGBB si tema = 'personalizado'
    modo ENUM('claro', 'oscuro', 'sistema') NOT NULL DEFAULT 'claro',  -- [v2.1]
    ultimo_login DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_usuarios_roles
        FOREIGN KEY (rol_id) REFERENCES roles(id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE sesiones_usuario (
    id CHAR(36) PRIMARY KEY,
    usuario_id INT NOT NULL,
    token_hash VARCHAR(255) NOT NULL,
    ip_origen VARCHAR(45) NULL,
    user_agent TEXT NULL,
    expira_en DATETIME NOT NULL,
    revocada BOOLEAN NOT NULL DEFAULT FALSE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sesiones_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_sesiones_expira (expira_en),
    INDEX idx_sesiones_usuario (usuario_id)
) ENGINE=InnoDB;

-- [v2.2] Enlaces para restablecer la contraseña ("¿Olvidaste tu contraseña?").
-- Se guarda solo el hash SHA-256 del token; el token viaja únicamente en el
-- correo. Cada enlace caduca y sirve una sola vez.
CREATE TABLE recuperaciones_password (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expira_en DATETIME NOT NULL,
    usado_en DATETIME NULL,
    ip_origen VARCHAR(45) NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_recuperaciones_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_recuperaciones_usuario (usuario_id, creado_en),
    INDEX idx_recuperaciones_ip (ip_origen, creado_en)
) ENGINE=InnoDB;

-- ============================================================
-- 2. ACADÉMICO
-- ============================================================

CREATE TABLE periodos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_periodos_fechas CHECK (fecha_fin >= fecha_inicio)
) ENGINE=InnoDB;

-- [v2] Academia: agrupa materias por área de conocimiento (Ciencias
-- Básicas: matemáticas, física...; Humanidades; Electrónica; ...).
-- Es independiente de la coordinación: una materia de Ciencias Básicas
-- puede estar a cargo de cualquier coordinación y en varias carreras.
CREATE TABLE academias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    clave VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL UNIQUE,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Coordinación: unidad académica que tiene a su cargo materias y
-- carreras (por ejemplo ITCT o Mecatrónica).
CREATE TABLE coordinaciones (
    id INT AUTO_INCREMENT PRIMARY KEY,
    clave VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL UNIQUE,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Cada carrera pertenece a una coordinación.
CREATE TABLE carreras (
    id INT AUTO_INCREMENT PRIMARY KEY,
    clave VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL UNIQUE,
    coordinacion_id INT NOT NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_carreras_coordinacion
        FOREIGN KEY (coordinacion_id) REFERENCES coordinaciones(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_carreras_coordinacion (coordinacion_id)
) ENGINE=InnoDB;

-- coordinacion_id: coordinación a cargo de la materia (puede cerrar y
-- reabrir sus planes). academia_id [v2]: academia a la que pertenece.
CREATE TABLE materias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    clave VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL UNIQUE,
    descripcion TEXT NULL,
    coordinacion_id INT NOT NULL,
    academia_id INT NULL,                                -- [v2]
    creditos DECIMAL(4,1) NULL,
    horas_teoria SMALLINT UNSIGNED NULL,
    horas_practica SMALLINT UNSIGNED NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_materias_coordinacion
        FOREIGN KEY (coordinacion_id) REFERENCES coordinaciones(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_materias_academia                      -- [v2]
        FOREIGN KEY (academia_id) REFERENCES academias(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_materias_creditos CHECK (creditos IS NULL OR creditos >= 0),
    INDEX idx_materias_nombre (nombre),
    INDEX idx_materias_coordinacion (coordinacion_id),
    INDEX idx_materias_academia (academia_id)
) ENGINE=InnoDB;

-- Seriación: requisito_id es la materia anterior de materia_id.
-- Ej.: (Programación Aplicada, Fundamentos de Programación).
CREATE TABLE materias_seriacion (
    materia_id INT NOT NULL,
    requisito_id INT NOT NULL,
    PRIMARY KEY (materia_id, requisito_id),
    CONSTRAINT fk_seriacion_materia
        FOREIGN KEY (materia_id) REFERENCES materias(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_seriacion_requisito
        FOREIGN KEY (requisito_id) REFERENCES materias(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_seriacion_distinta CHECK (materia_id <> requisito_id),
    INDEX idx_seriacion_requisito (requisito_id)
) ENGINE=InnoDB;

-- Plan de estudios: una materia puede pertenecer a varias carreras.
CREATE TABLE materias_carreras (
    materia_id INT NOT NULL,
    carrera_id INT NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    semestre_ideal TINYINT UNSIGNED NULL,
    PRIMARY KEY (materia_id, carrera_id),
    CONSTRAINT fk_materias_carreras_materia
        FOREIGN KEY (materia_id) REFERENCES materias(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_materias_carreras_carrera
        FOREIGN KEY (carrera_id) REFERENCES carreras(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_materias_semestre_ideal CHECK (semestre_ideal IS NULL OR semestre_ideal BETWEEN 1 AND 12),
    INDEX idx_materias_carreras_carrera (carrera_id)
) ENGINE=InnoDB;

-- Un usuario con rol coordinador puede estar a cargo de una o varias
-- coordinaciones.
CREATE TABLE coordinadores_coordinaciones (
    usuario_id INT NOT NULL,
    coordinacion_id INT NOT NULL,
    asignado_por INT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (usuario_id, coordinacion_id),
    CONSTRAINT fk_coordinadores_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_coordinadores_coordinacion
        FOREIGN KEY (coordinacion_id) REFERENCES coordinaciones(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_coordinadores_asignado_por
        FOREIGN KEY (asignado_por) REFERENCES usuarios(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_coordinadores_coordinacion (coordinacion_id)
) ENGINE=InnoDB;

-- [v2] Un usuario con rol jefe_academia puede estar a cargo de una o
-- varias academias.
CREATE TABLE jefes_academia (
    usuario_id INT NOT NULL,
    academia_id INT NOT NULL,
    asignado_por INT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (usuario_id, academia_id),
    CONSTRAINT fk_jefes_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_jefes_academia
        FOREIGN KEY (academia_id) REFERENCES academias(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_jefes_asignado_por
        FOREIGN KEY (asignado_por) REFERENCES usuarios(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_jefes_academia (academia_id)
) ENGINE=InnoDB;

CREATE TABLE grupos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    materia_id INT NOT NULL,
    periodo_id INT NOT NULL,
    nombre_grupo VARCHAR(50) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_grupos_materias
        FOREIGN KEY (materia_id) REFERENCES materias(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_grupos_periodos
        FOREIGN KEY (periodo_id) REFERENCES periodos(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT uq_grupo_materia_periodo
        UNIQUE (materia_id, periodo_id, nombre_grupo)
) ENGINE=InnoDB;

CREATE TABLE asignaciones_docentes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    grupo_id INT NOT NULL,
    asignado_por INT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_asignaciones_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_asignaciones_grupo
        FOREIGN KEY (grupo_id) REFERENCES grupos(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_asignaciones_asignado_por
        FOREIGN KEY (asignado_por) REFERENCES usuarios(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT uq_asignacion_usuario_grupo UNIQUE (usuario_id, grupo_id),
    INDEX idx_asignaciones_grupo (grupo_id)
) ENGINE=InnoDB;

-- ============================================================
-- 3. PLANES DE TRABAJO
-- El contenido se edita en la aplicación y se envía como JSON.
-- La aplicación valida los campos del JSON antes de guardarlo.
-- ============================================================

-- periodo_id [v2]: periodo escolar que el maestro elige en el formulario.
-- Al crear el plan se llena con el periodo del grupo.
CREATE TABLE planes_trabajo (
    id INT AUTO_INCREMENT PRIMARY KEY,
    asignacion_docente_id INT NOT NULL UNIQUE,
    periodo_id INT NULL,                                  -- [v2]
    contenido JSON NOT NULL,
    estado ENUM('pendiente', 'en_proceso', 'cerrado')
        NOT NULL DEFAULT 'pendiente',
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_planes_asignacion
        FOREIGN KEY (asignacion_docente_id) REFERENCES asignaciones_docentes(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_planes_periodo                          -- [v2]
        FOREIGN KEY (periodo_id) REFERENCES periodos(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_planes_estado (estado)
) ENGINE=InnoDB;

-- Cada fila guarda una instantánea del contenido del plan en ese momento.
-- Son inmutables: los triggers de abajo impiden UPDATE y DELETE.
CREATE TABLE versiones (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    plan_trabajo_id INT NOT NULL,
    numero_version INT NOT NULL,
    periodo_id INT NULL,                                  -- [v2]
    contenido JSON NOT NULL,
    comentario TEXT NULL,
    modificado_por_usuario_id INT NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_versiones_planes
        FOREIGN KEY (plan_trabajo_id) REFERENCES planes_trabajo(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_versiones_periodo
        FOREIGN KEY (periodo_id) REFERENCES periodos(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_versiones_usuario
        FOREIGN KEY (modificado_por_usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT uq_version_plan_numero UNIQUE (plan_trabajo_id, numero_version),
    CONSTRAINT chk_version_numero CHECK (numero_version >= 1),
    INDEX idx_versiones_fecha (creado_en),
    INDEX idx_versiones_plan_fecha (plan_trabajo_id, creado_en)
) ENGINE=InnoDB;

-- Mantiene el historial de versiones inmutable.
DELIMITER $$

CREATE TRIGGER trg_versiones_no_update
BEFORE UPDATE ON versiones
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Las versiones son inmutables: no se pueden modificar';
END$$

CREATE TRIGGER trg_versiones_no_delete
BEFORE DELETE ON versiones
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Las versiones son inmutables: no se pueden eliminar';
END$$

DELIMITER ;

-- Retroalimentación formal sobre un plan (coordinador, jefe de academia o
-- admin). Los maestros de materias seriadas solo pueden VER (definido en v2).
CREATE TABLE retroalimentaciones_plan (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    plan_trabajo_id INT NOT NULL,
    version_id BIGINT NULL,
    autor_usuario_id INT NOT NULL,
    comentario TEXT NOT NULL,
    atendida BOOLEAN NOT NULL DEFAULT FALSE,
    atendida_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_retro_plan
        FOREIGN KEY (plan_trabajo_id) REFERENCES planes_trabajo(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_retro_version
        FOREIGN KEY (version_id) REFERENCES versiones(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_retro_autor
        FOREIGN KEY (autor_usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_retro_plan (plan_trabajo_id, creado_en),
    INDEX idx_retro_atendida (atendida)
) ENGINE=InnoDB;

-- ============================================================
-- 4. COMUNICACIÓN  [v2]
-- ============================================================

-- Mensajes directos uno a uno (estilo chat). Una "conversación" es el
-- conjunto de mensajes entre dos usuarios. Quién puede escribirle a
-- quién lo valida la aplicación (supervisor <-> maestro supervisado).
CREATE TABLE mensajes_directos (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    remitente_id INT NOT NULL,
    destinatario_id INT NOT NULL,
    texto TEXT NOT NULL,
    leido_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_mensajes_remitente
        FOREIGN KEY (remitente_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_mensajes_destinatario
        FOREIGN KEY (destinatario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_mensajes_distintos CHECK (remitente_id <> destinatario_id),
    INDEX idx_mensajes_par (remitente_id, destinatario_id, id),
    INDEX idx_mensajes_no_leidos (destinatario_id, leido_en)
) ENGINE=InnoDB;

-- Foro abierto a los docentes: feedback, tips, inquietudes e ideas.
CREATE TABLE foro_temas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    autor_usuario_id INT NOT NULL,
    categoria ENUM('tips', 'feedback', 'inquietudes', 'ideas', 'general')
        NOT NULL DEFAULT 'general',
    titulo VARCHAR(200) NOT NULL,
    cuerpo TEXT NOT NULL,
    fijado BOOLEAN NOT NULL DEFAULT FALSE,
    cerrado BOOLEAN NOT NULL DEFAULT FALSE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    editado_en DATETIME NULL,
    ultima_actividad DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_foro_temas_autor
        FOREIGN KEY (autor_usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_foro_temas_actividad (fijado, ultima_actividad),
    INDEX idx_foro_temas_categoria (categoria)
) ENGINE=InnoDB;

CREATE TABLE foro_respuestas (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    tema_id INT NOT NULL,
    autor_usuario_id INT NOT NULL,
    cuerpo TEXT NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    editado_en DATETIME NULL,
    CONSTRAINT fk_foro_respuestas_tema
        FOREIGN KEY (tema_id) REFERENCES foro_temas(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_foro_respuestas_autor
        FOREIGN KEY (autor_usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_foro_respuestas_tema (tema_id, creado_en)
) ENGINE=InnoDB;

-- "Me sirve": un voto por usuario y respuesta.
CREATE TABLE foro_votos (
    respuesta_id BIGINT NOT NULL,
    usuario_id INT NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (respuesta_id, usuario_id),
    CONSTRAINT fk_foro_votos_respuesta
        FOREIGN KEY (respuesta_id) REFERENCES foro_respuestas(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_foro_votos_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- 5. AUDITORÍA
-- ============================================================

CREATE TABLE auditoria_eventos (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NULL,
    accion VARCHAR(100) NOT NULL,
    entidad VARCHAR(100) NOT NULL,
    entidad_id BIGINT NULL,
    descripcion TEXT NULL,
    ip_origen VARCHAR(45) NULL,
    user_agent TEXT NULL,
    metadata JSON NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_auditoria_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_auditoria_accion (accion),
    INDEX idx_auditoria_entidad (entidad, entidad_id),
    INDEX idx_auditoria_fecha (creado_en)
) ENGINE=InnoDB;

-- ============================================================
-- 6. FUNCIONES Y PROCEDIMIENTOS
-- ============================================================

DELIMITER $$

-- [v2] 1 si el usuario está activo y su rol tiene el permiso.
CREATE FUNCTION fn_tiene_permiso(p_usuario_id INT, p_clave VARCHAR(100))
RETURNS BOOLEAN
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;
    SELECT COUNT(*) INTO v_total
    FROM usuarios u
    JOIN roles_permisos rp ON rp.rol_id = u.rol_id
    JOIN permisos p ON p.id = rp.permiso_id
    WHERE u.id = p_usuario_id AND u.activo = TRUE AND p.clave = p_clave;
    RETURN v_total > 0;
END$$

-- [v2] EDITAR el contenido del plan:
--   (a) el maestro asignado (asignación activa) con planes.editar_propios, o
--   (b) quien tenga admin.editar_todos_planes (superadmin).
-- Coordinadores, jefes de academia y admins solo VEN.
CREATE FUNCTION fn_puede_editar_plan(p_plan_id INT, p_usuario_id INT)
RETURNS BOOLEAN
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;

    IF fn_tiene_permiso(p_usuario_id, 'admin.editar_todos_planes') THEN
        RETURN TRUE;
    END IF;

    SELECT COUNT(*) INTO v_total
    FROM planes_trabajo pt
    JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
    WHERE pt.id = p_plan_id
      AND ad.usuario_id = p_usuario_id
      AND ad.activo = TRUE;

    RETURN v_total > 0 AND fn_tiene_permiso(p_usuario_id, 'planes.editar_propios');
END$$

-- [v2] CERRAR / REABRIR un plan (planes.cerrar_reabrir) y además:
--   (a) admin.ver_todos_planes, o
--   (b) coordinador activo de la coordinación a cargo de la materia.
CREATE FUNCTION fn_puede_gestionar_plan(p_plan_id INT, p_usuario_id INT)
RETURNS BOOLEAN
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;

    IF NOT fn_tiene_permiso(p_usuario_id, 'planes.cerrar_reabrir') THEN
        RETURN FALSE;
    END IF;
    IF fn_tiene_permiso(p_usuario_id, 'admin.ver_todos_planes') THEN
        RETURN TRUE;
    END IF;

    SELECT COUNT(*) INTO v_total
    FROM planes_trabajo pt
    JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
    JOIN grupos g ON g.id = ad.grupo_id
    JOIN materias m ON m.id = g.materia_id
    JOIN coordinadores_coordinaciones cc ON cc.coordinacion_id = m.coordinacion_id
    WHERE pt.id = p_plan_id
      AND cc.usuario_id = p_usuario_id
      AND cc.activo = TRUE;

    RETURN v_total > 0;
END$$

-- [v2] VER el plan. Devuelve 1 si se cumple alguna:
--   (a) puede editarlo (maestro asignado o superadmin);
--   (b) admin.ver_todos_planes;
--   (c) coordinador.ver_planes_carrera y es coordinador activo de una
--       coordinación con alguna carrera cuyo plan de estudios incluye la
--       materia (sin importar la academia de la materia);
--   (d) academia.ver_planes y es jefe activo de la academia de la materia;
--   (e) planes.ver_seriadas y tiene una asignación activa en una materia
--       que está en la misma CADENA de seriación que la materia del plan
--       (cualquier materia anterior o posterior, no solo la inmediata). [v2.1]
CREATE FUNCTION fn_puede_ver_plan(p_plan_id INT, p_usuario_id INT)
RETURNS BOOLEAN
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;

    IF fn_puede_editar_plan(p_plan_id, p_usuario_id)
       OR fn_tiene_permiso(p_usuario_id, 'admin.ver_todos_planes') THEN
        RETURN TRUE;
    END IF;

    -- El maestro asignado siempre ve su plan (aunque la asignación esté inactiva)
    SELECT COUNT(*) INTO v_total
    FROM planes_trabajo pt
    JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
    WHERE pt.id = p_plan_id AND ad.usuario_id = p_usuario_id;
    IF v_total > 0 AND fn_tiene_permiso(p_usuario_id, 'planes.ver_propios') THEN
        RETURN TRUE;
    END IF;

    IF fn_tiene_permiso(p_usuario_id, 'coordinador.ver_planes_carrera') THEN
        SELECT COUNT(*) INTO v_total
        FROM planes_trabajo pt
        JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
        JOIN grupos g ON g.id = ad.grupo_id
        JOIN materias_carreras mc ON mc.materia_id = g.materia_id
        JOIN carreras c ON c.id = mc.carrera_id
        JOIN coordinadores_coordinaciones cc ON cc.coordinacion_id = c.coordinacion_id
        WHERE pt.id = p_plan_id
          AND cc.usuario_id = p_usuario_id
          AND cc.activo = TRUE;
        IF v_total > 0 THEN RETURN TRUE; END IF;
    END IF;

    IF fn_tiene_permiso(p_usuario_id, 'academia.ver_planes') THEN
        SELECT COUNT(*) INTO v_total
        FROM planes_trabajo pt
        JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
        JOIN grupos g ON g.id = ad.grupo_id
        JOIN materias m ON m.id = g.materia_id
        JOIN jefes_academia ja ON ja.academia_id = m.academia_id
        WHERE pt.id = p_plan_id
          AND ja.usuario_id = p_usuario_id
          AND ja.activo = TRUE;
        IF v_total > 0 THEN RETURN TRUE; END IF;
    END IF;

    IF fn_tiene_permiso(p_usuario_id, 'planes.ver_seriadas') THEN
        -- [v2.1] Cadena completa: requisitos de requisitos (antes) y materias
        -- que dependen de las suyas (después), a cualquier distancia.
        -- El límite de 30 niveles evita ciclos si alguien captura una seriación circular.
        WITH RECURSIVE
        mias AS (
            SELECT DISTINCT g.materia_id
            FROM asignaciones_docentes ad
            JOIN grupos g ON g.id = ad.grupo_id
            WHERE ad.usuario_id = p_usuario_id AND ad.activo = TRUE
        ),
        antes (materia_id, nivel) AS (
            SELECT s.requisito_id, 1 FROM materias_seriacion s JOIN mias ON s.materia_id = mias.materia_id
            UNION ALL
            SELECT s.requisito_id, a.nivel + 1 FROM materias_seriacion s
            JOIN antes a ON s.materia_id = a.materia_id WHERE a.nivel < 30
        ),
        despues (materia_id, nivel) AS (
            SELECT s.materia_id, 1 FROM materias_seriacion s JOIN mias ON s.requisito_id = mias.materia_id
            UNION ALL
            SELECT s.materia_id, d.nivel + 1 FROM materias_seriacion s
            JOIN despues d ON s.requisito_id = d.materia_id WHERE d.nivel < 30
        )
        SELECT COUNT(*) INTO v_total
        FROM planes_trabajo pt
        JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
        JOIN grupos g ON g.id = ad.grupo_id
        WHERE pt.id = p_plan_id
          AND g.materia_id IN (SELECT materia_id FROM antes
                               UNION SELECT materia_id FROM despues);
        IF v_total > 0 THEN RETURN TRUE; END IF;
    END IF;

    RETURN FALSE;
END$$

-- ------------------------------------------------------------
-- Guardar una edición en línea. [v2] Recibe el periodo elegido.
-- Actualiza el plan y crea una versión histórica en una transacción.
-- ------------------------------------------------------------
CREATE PROCEDURE sp_guardar_plan(
    IN p_plan_id INT,
    IN p_usuario_id INT,
    IN p_periodo_id INT,
    IN p_contenido JSON,
    IN p_comentario TEXT,
    OUT p_numero_version INT
)
BEGIN
    DECLARE v_estado VARCHAR(20) DEFAULT NULL;
    DECLARE v_siguiente INT DEFAULT 1;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF p_contenido IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El contenido del plan no puede estar vacío';
    END IF;

    START TRANSACTION;

    SELECT estado INTO v_estado
    FROM planes_trabajo
    WHERE id = p_plan_id
    FOR UPDATE;

    IF v_estado IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El plan de trabajo no existe';
    END IF;

    IF v_estado = 'cerrado' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El plan de trabajo está cerrado';
    END IF;

    IF NOT fn_puede_editar_plan(p_plan_id, p_usuario_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El usuario no tiene permiso para editar este plan';
    END IF;

    IF p_periodo_id IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM periodos WHERE id = p_periodo_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El periodo seleccionado no existe';
    END IF;

    SELECT COALESCE(MAX(numero_version), 0) + 1
      INTO v_siguiente
    FROM versiones
    WHERE plan_trabajo_id = p_plan_id;

    UPDATE planes_trabajo
    SET contenido = p_contenido,
        periodo_id = COALESCE(p_periodo_id, periodo_id),
        estado = 'en_proceso'
    WHERE id = p_plan_id;

    INSERT INTO versiones (
        plan_trabajo_id, numero_version, periodo_id, contenido, comentario, modificado_por_usuario_id
    )
    SELECT p_plan_id, v_siguiente, periodo_id, p_contenido, p_comentario, p_usuario_id
    FROM planes_trabajo WHERE id = p_plan_id;

    INSERT INTO auditoria_eventos (
        usuario_id, accion, entidad, entidad_id, descripcion
    ) VALUES (
        p_usuario_id, 'editar_plan', 'planes_trabajo', p_plan_id,
        CONCAT('Se guardó la versión ', v_siguiente, ' del plan')
    );

    SET p_numero_version = v_siguiente;
    COMMIT;
END$$

-- ------------------------------------------------------------
-- Cerrar un plan 'en_proceso'. [v2] Usa fn_puede_gestionar_plan.
-- ------------------------------------------------------------
CREATE PROCEDURE sp_cerrar_plan(
    IN p_plan_id INT,
    IN p_usuario_id INT,
    IN p_comentario TEXT
)
BEGIN
    DECLARE v_estado VARCHAR(20) DEFAULT NULL;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT estado INTO v_estado
    FROM planes_trabajo
    WHERE id = p_plan_id
    FOR UPDATE;

    IF v_estado IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El plan de trabajo no existe';
    END IF;

    IF NOT fn_puede_gestionar_plan(p_plan_id, p_usuario_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El usuario no tiene permiso para cerrar este plan';
    END IF;

    IF v_estado = 'cerrado' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El plan de trabajo ya está cerrado';
    END IF;

    IF v_estado = 'pendiente' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'No se puede cerrar un plan que aún no ha sido editado';
    END IF;

    UPDATE planes_trabajo SET estado = 'cerrado' WHERE id = p_plan_id;

    INSERT INTO auditoria_eventos (
        usuario_id, accion, entidad, entidad_id, descripcion, metadata
    ) VALUES (
        p_usuario_id, 'cerrar_plan', 'planes_trabajo', p_plan_id,
        'Se cerró el plan de trabajo', JSON_OBJECT('comentario', p_comentario)
    );

    COMMIT;
END$$

-- ------------------------------------------------------------
-- Reabrir un plan cerrado. El motivo es obligatorio.
-- ------------------------------------------------------------
CREATE PROCEDURE sp_reabrir_plan(
    IN p_plan_id INT,
    IN p_usuario_id INT,
    IN p_motivo TEXT
)
BEGIN
    DECLARE v_estado VARCHAR(20) DEFAULT NULL;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF p_motivo IS NULL OR TRIM(p_motivo) = '' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El motivo de reapertura es obligatorio';
    END IF;

    START TRANSACTION;

    SELECT estado INTO v_estado
    FROM planes_trabajo
    WHERE id = p_plan_id
    FOR UPDATE;

    IF v_estado IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El plan de trabajo no existe';
    END IF;

    IF NOT fn_puede_gestionar_plan(p_plan_id, p_usuario_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'El usuario no tiene permiso para reabrir este plan';
    END IF;

    IF v_estado <> 'cerrado' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Solo se puede reabrir un plan cerrado';
    END IF;

    UPDATE planes_trabajo SET estado = 'en_proceso' WHERE id = p_plan_id;

    INSERT INTO auditoria_eventos (
        usuario_id, accion, entidad, entidad_id, descripcion, metadata
    ) VALUES (
        p_usuario_id, 'reabrir_plan', 'planes_trabajo', p_plan_id,
        'Se reabrió el plan de trabajo', JSON_OBJECT('motivo', p_motivo)
    );

    COMMIT;
END$$

DELIMITER ;

-- ============================================================
-- 7. VISTAS
-- [v2] v_planes_detalle agrega clave de profesor, coordinación, academia
-- y usa el periodo elegido en el plan (o el del grupo si no hay).
-- ============================================================
CREATE OR REPLACE VIEW v_planes_detalle AS
SELECT
    pt.id AS plan_id,
    pt.estado,
    pt.creado_en,
    pt.actualizado_en,
    (SELECT MAX(v.numero_version)
       FROM versiones v
      WHERE v.plan_trabajo_id = pt.id) AS version_actual,
    u.id AS maestro_id,
    CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS maestro,
    u.email AS maestro_email,
    u.clave_profesor,
    mat.id AS materia_id,
    mat.clave AS materia_clave,
    mat.nombre AS materia,
    co.id AS coordinacion_id,
    co.nombre AS coordinacion,
    ac.id AS academia_id,
    ac.nombre AS academia,
    per.id AS periodo_id,
    per.nombre AS periodo,
    per.fecha_inicio AS periodo_inicio,
    g.id AS grupo_id,
    g.nombre_grupo AS grupo,
    ad.activo AS asignacion_activa
FROM planes_trabajo pt
JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
JOIN usuarios u ON u.id = ad.usuario_id
JOIN grupos g ON g.id = ad.grupo_id
JOIN materias mat ON mat.id = g.materia_id
JOIN coordinaciones co ON co.id = mat.coordinacion_id
LEFT JOIN academias ac ON ac.id = mat.academia_id
JOIN periodos per ON per.id = COALESCE(pt.periodo_id, g.periodo_id);

CREATE OR REPLACE VIEW v_historial_versiones AS
SELECT
    v.id AS version_id,
    v.plan_trabajo_id AS plan_id,
    v.numero_version,
    v.comentario,
    v.creado_en,
    v.modificado_por_usuario_id AS modificado_por_id,
    CONCAT_WS(' ', um.nombre, um.apellido_paterno, um.apellido_materno)
        AS modificado_por,
    ad.usuario_id AS maestro_id,
    CONCAT_WS(' ', ud.nombre, ud.apellido_paterno, ud.apellido_materno)
        AS maestro,
    mat.clave AS materia_clave,
    mat.nombre AS materia,
    per.nombre AS periodo,
    g.nombre_grupo AS grupo
FROM versiones v
JOIN planes_trabajo pt ON pt.id = v.plan_trabajo_id
JOIN asignaciones_docentes ad ON ad.id = pt.asignacion_docente_id
JOIN usuarios ud ON ud.id = ad.usuario_id
JOIN usuarios um ON um.id = v.modificado_por_usuario_id
JOIN grupos g ON g.id = ad.grupo_id
JOIN materias mat ON mat.id = g.materia_id
JOIN periodos per ON per.id = COALESCE(v.periodo_id, g.periodo_id);

-- ============================================================
-- 8. ROLES Y PERMISOS (catálogo base, necesario en producción)
-- ============================================================

INSERT INTO roles (nombre, descripcion) VALUES
('maestro', 'Edita sus propios planes y ve (sin editar) los de toda la cadena de seriación de sus materias.'),
('coordinador', 'Ve los planes de las materias de las carreras de su coordinación, envía mensajes a los maestros, da retroalimentación y cierra/reabre los planes de las materias a su cargo.'),
('jefe_academia', 'Ve los planes de las materias de su academia, envía mensajes a los maestros y da retroalimentación.'),
('admin', 'Ve todos los planes, consulta estadísticas, cierra/reabre planes, gestiona asignaciones y modera el foro.'),
('superadmin', 'Administra usuarios, permisos y catálogos. Tiene todos los permisos.');

INSERT INTO permisos (clave, descripcion) VALUES
('planes.ver_propios', 'Consultar los planes asignados al maestro'),
('planes.editar_propios', 'Editar los planes asignados al maestro'),
('planes.ver_seriadas', 'Consultar los planes de las materias de su cadena de seriación (anteriores y posteriores)'),
('planes.retroalimentar', 'Dejar retroalimentación en los planes que puede ver'),
('planes.cerrar_reabrir', 'Cerrar y reabrir planes (admin o coordinación a cargo de la materia)'),
('coordinador.ver_planes_carrera', 'Consultar los planes de las materias de las carreras de sus coordinaciones'),
('academia.ver_planes', 'Consultar los planes de las materias de sus academias'),
('admin.ver_todos_planes', 'Consultar todos los planes'),
('admin.editar_todos_planes', 'Editar cualquier plan de trabajo'),
('admin.estadisticas', 'Consultar estadísticas y exportar la información de los planes'),
('admin.gestionar_asignaciones', 'Administrar asignaciones docentes'),
('mensajes.usar', 'Usar los mensajes directos'),
('mensajes.iniciar', 'Iniciar conversaciones con los maestros que supervisa'),
('foro.participar', 'Publicar temas y respuestas en el foro'),
('foro.moderar', 'Fijar, cerrar y borrar temas o respuestas del foro'),
('superadmin.gestionar_usuarios', 'Crear y actualizar usuarios'),
('superadmin.gestionar_permisos', 'Administrar roles y permisos'),
('superadmin.gestionar_catalogos', 'Gestionar materias, periodos, grupos, carreras, coordinaciones y academias');

INSERT INTO roles_permisos (rol_id, permiso_id)
SELECT r.id, p.id FROM roles r JOIN permisos p ON p.clave IN (
    'planes.ver_propios', 'planes.editar_propios', 'planes.ver_seriadas',
    'mensajes.usar', 'foro.participar')
WHERE r.nombre = 'maestro';

INSERT INTO roles_permisos (rol_id, permiso_id)
SELECT r.id, p.id FROM roles r JOIN permisos p ON p.clave IN (
    'planes.ver_propios', 'planes.editar_propios', 'planes.ver_seriadas',
    'planes.retroalimentar', 'planes.cerrar_reabrir', 'coordinador.ver_planes_carrera',
    'mensajes.usar', 'mensajes.iniciar', 'foro.participar')
WHERE r.nombre = 'coordinador';

INSERT INTO roles_permisos (rol_id, permiso_id)
SELECT r.id, p.id FROM roles r JOIN permisos p ON p.clave IN (
    'planes.ver_propios', 'planes.editar_propios', 'planes.ver_seriadas',
    'planes.retroalimentar', 'academia.ver_planes',
    'mensajes.usar', 'mensajes.iniciar', 'foro.participar')
WHERE r.nombre = 'jefe_academia';

INSERT INTO roles_permisos (rol_id, permiso_id)
SELECT r.id, p.id FROM roles r JOIN permisos p ON p.clave IN (
    'planes.retroalimentar', 'planes.cerrar_reabrir', 'admin.ver_todos_planes',
    'admin.estadisticas', 'admin.gestionar_asignaciones',
    'mensajes.usar', 'mensajes.iniciar', 'foro.participar', 'foro.moderar')
WHERE r.nombre = 'admin';

INSERT INTO roles_permisos (rol_id, permiso_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permisos p
WHERE r.nombre = 'superadmin';

-- Para crear el primer usuario administrador en el servidor real:
--   python scripts/crear_admin.py
