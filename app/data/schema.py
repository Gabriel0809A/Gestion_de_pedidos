"""Definición del esquema relacional SQLite (4FN con UUIDv4) y datos ficticios iniciales.

Criterios clave aplicados:
- Todas las tablas utilizan identificadores UUIDv4 almacenados como TEXT PRIMARY KEY.
- La tabla `usuarios` separa `nombres` y `apellidos` (ambos obligatorios y no vacíos).
- El modelo cumple 1FN, 2FN, 3FN y 4FN (sin columnas derivables redundantes ni
  dependencias multivaluadas).
- Borrado lógico (`activo = 0` o estado `ANULADO`) para entidades con historial o
  trazabilidad contable (`ON DELETE RESTRICT` en referencias históricas).
- Borrado físico en cascada (`ON DELETE CASCADE`) para `platos.categoria_id` y
  `detalle_pedidos.pedido_id` cuando se elimina un registro padre sin historial
  protegido.
- Semilla idempotente exclusivamente con datos ficticios de prueba.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import secrets
import sqlite3

from app.data.database import DatabaseManager, cursor_seguro, generar_uuid


ITERACIONES_PBKDF2_SEMILLA = 200_000


DDL_TABLAS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS usuarios (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        username TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(username)) > 0),
        nombres TEXT NOT NULL CHECK (LENGTH(TRIM(nombres)) > 0),
        apellidos TEXT NOT NULL CHECK (LENGTH(TRIM(apellidos)) > 0),
        password_hash TEXT NOT NULL CHECK (LENGTH(TRIM(password_hash)) > 0),
        password_salt TEXT NOT NULL CHECK (LENGTH(TRIM(password_salt)) > 0),
        rol TEXT NOT NULL CHECK (rol IN ('ADMIN', 'CAJERO', 'MOZO', 'COCINA')),
        activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
        creado_en TEXT NOT NULL CHECK (LENGTH(TRIM(creado_en)) > 0)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS mesas (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        numero INTEGER NOT NULL UNIQUE CHECK (numero > 0),
        capacidad INTEGER NOT NULL CHECK (capacidad > 0),
        ubicacion TEXT NOT NULL CHECK (LENGTH(TRIM(ubicacion)) > 0),
        estado TEXT NOT NULL DEFAULT 'DISPONIBLE'
            CHECK (estado IN ('DISPONIBLE', 'OCUPADA', 'POR_COBRAR')),
        activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
        version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS categorias (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        nombre TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(nombre)) > 0),
        descripcion TEXT NOT NULL DEFAULT '',
        orden_visual INTEGER NOT NULL DEFAULT 0 CHECK (orden_visual >= 0),
        activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS platos (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        categoria_id TEXT NOT NULL
            REFERENCES categorias(id) ON DELETE CASCADE,
        nombre TEXT NOT NULL CHECK (LENGTH(TRIM(nombre)) > 0),
        descripcion TEXT NOT NULL DEFAULT '',
        precio REAL NOT NULL CHECK (precio >= 0),
        disponible INTEGER NOT NULL DEFAULT 1 CHECK (disponible IN (0, 1)),
        stock INTEGER NULL CHECK (stock IS NULL OR stock >= 0),
        activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
        UNIQUE (categoria_id, nombre)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS pedidos (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        mesa_id TEXT NOT NULL
            REFERENCES mesas(id) ON DELETE RESTRICT,
        mozo_id TEXT NOT NULL
            REFERENCES usuarios(id) ON DELETE RESTRICT,
        estado TEXT NOT NULL DEFAULT 'REGISTRADO'
            CHECK (estado IN (
                'REGISTRADO',
                'EN_PREPARACION',
                'LISTO',
                'ENTREGADO',
                'PAGADO',
                'ANULADO'
            )),
        observaciones TEXT NOT NULL DEFAULT '',
        descuento REAL NOT NULL DEFAULT 0 CHECK (descuento >= 0),
        creado_en TEXT NOT NULL CHECK (LENGTH(TRIM(creado_en)) > 0),
        actualizado_en TEXT NOT NULL CHECK (LENGTH(TRIM(actualizado_en)) > 0),
        cerrado_en TEXT NULL,
        motivo_anulacion TEXT NULL
            CHECK (motivo_anulacion IS NULL OR LENGTH(TRIM(motivo_anulacion)) > 0),
        anulado_por TEXT NULL
            REFERENCES usuarios(id) ON DELETE RESTRICT,
        version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS detalle_pedidos (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        pedido_id TEXT NOT NULL
            REFERENCES pedidos(id) ON DELETE CASCADE,
        plato_id TEXT NOT NULL
            REFERENCES platos(id) ON DELETE RESTRICT,
        cantidad INTEGER NOT NULL CHECK (cantidad > 0),
        precio_unitario REAL NOT NULL CHECK (precio_unitario >= 0),
        notas_cocina TEXT NOT NULL DEFAULT '',
        estado TEXT NOT NULL DEFAULT 'REGISTRADO'
            CHECK (estado IN (
                'REGISTRADO',
                'EN_PREPARACION',
                'LISTO',
                'ENTREGADO',
                'ANULADO'
            )),
        actualizado_en TEXT NOT NULL CHECK (LENGTH(TRIM(actualizado_en)) > 0),
        actualizado_por TEXT NULL
            REFERENCES usuarios(id) ON DELETE RESTRICT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS pagos (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        pedido_id TEXT NOT NULL UNIQUE
            REFERENCES pedidos(id) ON DELETE RESTRICT,
        cajero_id TEXT NOT NULL
            REFERENCES usuarios(id) ON DELETE RESTRICT,
        metodo_pago TEXT NOT NULL
            CHECK (metodo_pago IN ('EFECTIVO', 'TARJETA', 'TRANSFERENCIA', 'YAPE_PLIN')),
        monto_total REAL NOT NULL CHECK (monto_total >= 0),
        monto_recibido REAL NOT NULL CHECK (monto_recibido >= monto_total),
        pagado_en TEXT NOT NULL CHECK (LENGTH(TRIM(pagado_en)) > 0)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS auditoria_eventos (
        id TEXT PRIMARY KEY CHECK (LENGTH(TRIM(id)) = 36),
        usuario_id TEXT NULL
            REFERENCES usuarios(id) ON DELETE RESTRICT,
        rol_usuario TEXT NULL
            CHECK (rol_usuario IS NULL OR rol_usuario IN ('ADMIN', 'CAJERO', 'MOZO', 'COCINA')),
        entidad TEXT NOT NULL CHECK (LENGTH(TRIM(entidad)) > 0),
        entidad_id TEXT NULL
            CHECK (entidad_id IS NULL OR LENGTH(TRIM(entidad_id)) = 36),
        accion TEXT NOT NULL CHECK (LENGTH(TRIM(accion)) > 0),
        estado_anterior TEXT NULL,
        estado_nuevo TEXT NULL,
        detalle TEXT NOT NULL DEFAULT '',
        creado_en TEXT NOT NULL CHECK (LENGTH(TRIM(creado_en)) > 0)
    );
    """,
)


DDL_INDICES: tuple[str, ...] = (
    """
    CREATE UNIQUE INDEX IF NOT EXISTS ux_pedido_activo_mesa
    ON pedidos (mesa_id)
    WHERE estado NOT IN ('PAGADO', 'ANULADO');
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_pedidos_mesa_estado
    ON pedidos (mesa_id, estado);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_detalle_pedido_estado
    ON detalle_pedidos (pedido_id, estado);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_detalle_plato
    ON detalle_pedidos (plato_id);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_platos_categoria_act_disp
    ON platos (categoria_id, activo, disponible);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_auditoria_entidad_fecha
    ON auditoria_eventos (entidad, entidad_id, creado_en);
    """,
)


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _derivar_password_semilla(password_plano: str) -> tuple[str, str]:
    """Genera salt aleatorio y hash PBKDF2-HMAC-SHA256 para usuarios ficticios iniciales."""
    salt = secrets.token_hex(16)
    derivado = hashlib.pbkdf2_hmac(
        "sha256",
        password_plano.encode("utf-8"),
        salt.encode("utf-8"),
        ITERACIONES_PBKDF2_SEMILLA,
    ).hex()
    return derivado, salt


def crear_esquema(conexion: sqlite3.Connection) -> None:
    """Crea todas las tablas e índices del modelo relacional si no existen."""
    with cursor_seguro(conexion) as cursor:
        for sentencia_tabla in DDL_TABLAS:
            cursor.execute(sentencia_tabla)
        for sentencia_indice in DDL_INDICES:
            cursor.execute(sentencia_indice)


def _tabla_vacia(conexion: sqlite3.Connection, tabla: str) -> bool:
    tablas_permitidas = {"usuarios", "mesas", "categorias", "platos"}
    if tabla not in tablas_permitidas:
        raise ValueError(f"Tabla no permitida para verificación de semilla: {tabla}")
    with cursor_seguro(conexion) as cursor:
        cursor.execute(f"SELECT COUNT(*) AS total FROM {tabla};")
        fila = cursor.fetchone()
        return int(fila["total"]) == 0


def sembrar_datos_prueba(conexion: sqlite3.Connection) -> None:
    """Inserta datos ficticios iniciales de forma idempotente y parametrizada."""
    marca_tiempo = _ahora_iso()

    if _tabla_vacia(conexion, "usuarios"):
        usuarios_ficticios = (
            ("admin_demo", "Lucía", "Mendoza", "Admin123!", "ADMIN"),
            ("cajero_demo", "Mateo", "Ríos", "Cajero123!", "CAJERO"),
            ("mozo_demo", "Carlos", "Salazar", "Mozo123!", "MOZO"),
            ("cocina_demo", "Elena", "Paredes", "Cocina123!", "COCINA"),
        )
        with cursor_seguro(conexion) as cursor:
            for username, nombres, apellidos, clave_demo, rol in usuarios_ficticios:
                password_hash, password_salt = _derivar_password_semilla(clave_demo)
                cursor.execute(
                    """
                    INSERT INTO usuarios (
                        id, username, nombres, apellidos,
                        password_hash, password_salt, rol, activo, creado_en
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?);
                    """,
                    (
                        generar_uuid(),
                        username,
                        nombres,
                        apellidos,
                        password_hash,
                        password_salt,
                        rol,
                        marca_tiempo,
                    ),
                )

    if _tabla_vacia(conexion, "mesas"):
        mesas_ficticias = (
            (1, 2, "Salón Principal"),
            (2, 4, "Salón Principal"),
            (3, 4, "Salón Principal"),
            (4, 6, "Salón Principal"),
            (5, 2, "Terraza"),
            (6, 4, "Terraza"),
            (7, 6, "Salón Privado"),
            (8, 8, "Salón Privado"),
        )
        with cursor_seguro(conexion) as cursor:
            for numero, capacidad, ubicacion in mesas_ficticias:
                cursor.execute(
                    """
                    INSERT INTO mesas (
                        id, numero, capacidad, ubicacion, estado, activo, version
                    )
                    VALUES (?, ?, ?, ?, 'DISPONIBLE', 1, 1);
                    """,
                    (generar_uuid(), numero, capacidad, ubicacion),
                )

    if _tabla_vacia(conexion, "categorias"):
        categorias_ficticias = (
            ("Entradas", "Opciones ligeras para iniciar la comida", 1),
            ("Platos de Fondo", "Especialidades principales de la casa", 2),
            ("Bebidas", "Refrescos naturales y bebidas sin alcohol", 3),
            ("Postres", "Dulces artesanales del día", 4),
        )
        ids_categorias: dict[str, str] = {}
        with cursor_seguro(conexion) as cursor:
            for nombre, descripcion, orden_visual in categorias_ficticias:
                categoria_id = generar_uuid()
                ids_categorias[nombre] = categoria_id
                cursor.execute(
                    """
                    INSERT INTO categorias (
                        id, nombre, descripcion, orden_visual, activo
                    )
                    VALUES (?, ?, ?, ?, 1);
                    """,
                    (categoria_id, nombre, descripcion, orden_visual),
                )

        if _tabla_vacia(conexion, "platos"):
            platos_ficticios = (
                (
                    "Entradas",
                    "Causa de Pollo Clásica",
                    "Papa amarilla sazonada con ají amarillo y pollo deshilachado",
                    18.50,
                    25,
                ),
                (
                    "Entradas",
                    "Tequeños de Queso",
                    "Seis unidades crocantes acompañadas de salsa de palta",
                    16.00,
                    30,
                ),
                (
                    "Platos de Fondo",
                    "Lomo Saltado Tradicional",
                    "Lomo fino salteado al wok con arroz blanco y papas fritas",
                    38.00,
                    20,
                ),
                (
                    "Platos de Fondo",
                    "Ají de Gallina de la Casa",
                    "Pechuga deshilachada en crema de ají amarillo con arroz",
                    32.00,
                    18,
                ),
                (
                    "Platos de Fondo",
                    "Tallarines Verdes con Bistec",
                    "Pasta en salsa de albahaca y espinaca con bistec a la plancha",
                    35.00,
                    15,
                ),
                (
                    "Bebidas",
                    "Chicha Morada Jarra",
                    "Preparación artesanal de maíz morado, piña y especias",
                    15.00,
                    None,
                ),
                (
                    "Bebidas",
                    "Limonada Frozen",
                    "Limonada fresca granizada al momento",
                    12.00,
                    None,
                ),
                (
                    "Postres",
                    "Suspiro a la Limeña",
                    "Manjar blanco casero coronado con merengue al oporto",
                    14.50,
                    12,
                ),
                (
                    "Postres",
                    "Mazamorra Morada",
                    "Postre tradicional con frutas secas y canela",
                    11.00,
                    15,
                ),
            )
            with cursor_seguro(conexion) as cursor:
                for categoria_nombre, nombre, descripcion, precio, stock in platos_ficticios:
                    cursor.execute(
                        """
                        INSERT INTO platos (
                            id, categoria_id, nombre, descripcion,
                            precio, disponible, stock, activo
                        )
                        VALUES (?, ?, ?, ?, ?, 1, ?, 1);
                        """,
                        (
                            generar_uuid(),
                            ids_categorias[categoria_nombre],
                            nombre,
                            descripcion,
                            precio,
                            stock,
                        ),
                    )


def inicializar_base_datos(
    db: DatabaseManager,
    incluir_datos_prueba: bool = True,
) -> None:
    """Inicializa el esquema relacional y la semilla ficticia en una transacción atómica."""
    with db.transaccion() as conexion:
        crear_esquema(conexion)
        if incluir_datos_prueba:
            sembrar_datos_prueba(conexion)
