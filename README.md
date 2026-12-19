# Sistema de Gestión de Pedidos para Restaurante

Aplicación de escritorio en **Python** para la gestión operativa integral de un restaurante: control de salón y mesas, toma de pedidos, monitor de cocina, caja y cobros, administración de menú/usuarios y registro de auditoría, con persistencia en **SQLite**.

---

## Resumen para reclutadores

- **Problema que resuelve:** Centraliza el flujo completo de atención en un restaurante —desde que el mozo abre una mesa y registra el pedido, pasando por la preparación en cocina, hasta el cobro en caja y la trazabilidad de cada acción— eliminando desorden entre áreas y evitando conflictos de estado.
- **Stack principal:** Python, Tkinter (`tkinter` / `ttk`), Pillow (`PIL`) para iconos/fondos, SQLite (modo WAL con claves foráneas y transacciones atómicas `BEGIN IMMEDIATE`), PyInstaller para empaquetado a `.exe`.
- **Mi rol en el proyecto:** Desarrollo completo (arquitectura en capas, diseño de base de datos relacional en 4FN con UUIDv4, lógica de servicios, autenticación con `PBKDF2-HMAC-SHA256`, interfaz gráfica modular por roles y empaquetado).
- **Estado actual:** Proyecto **activo** y funcional, con **base de datos SQLite operativa** (`data/restaurante.db`), esquema relacional normalizado, semilla idempotente de datos de prueba y ejecutable compilado localmente con PyInstaller.

---

## Arquitectura

El proyecto sigue una **arquitectura en capas con inyección de dependencias** (ensamblada en `main.py` como *Composition Root*):

```text
UI (Tkinter / Views)
   │  invoca casos de uso
   ▼
AppController (coordinación de vistas y sesión)
   │
   ▼
Services (lógica de negocio, permisos por rol, EventBus)
   │  usa transacciones atómicas
   ▼
Repositories (consultas SQL parametrizadas)
   │
   ▼
DatabaseManager (SQLite + WAL + foreign_keys + busy_timeout)
```

### Flujo de datos
1. La vista (`app/ui/views/`) captura la acción del usuario y la envía al servicio correspondiente mediante `AppController`.
2. El servicio (`app/services/`) valida permisos según el rol activo (`ADMIN`, `CAJERO`, `MOZO`, `COCINA`), ejecuta las reglas de negocio dentro de una transacción `BEGIN IMMEDIATE` y registra el evento en `auditoria_service`.
3. Tras confirmar el `COMMIT`, el servicio publica un `EventoDominio` en el `EventBus` interno para que las vistas suscritas se actualicen.

### Módulos principales

| Carpeta / Archivo | Responsabilidad |
| --- | --- |
| `main.py` | Punto de entrada y *Composition Root*: inicializa SQLite, repositorios, servicios, `EventBus` y `AppController`. |
| `app/config.py` | Configuración centralizada (`AppConfig`: ruta de BD, timeouts, iteraciones PBKDF2, tamaño de ventana e intervalo de refresco de cocina). |
| `app/domain/` | Enumeraciones (`enums.py`), modelos de dominio (`models.py`) y excepciones (`exceptions.py`). |
| `app/data/database.py` | `DatabaseManager`: conexiones seguras, PRAGMAs (`foreign_keys`, `WAL`, `busy_timeout`), transacciones atómicas y UUIDv4. |
| `app/data/schema.py` | Esquema relacional DDL (8 tablas, índices únicos y parciales) y semilla idempotente de datos de prueba. |
| `app/data/repositories/` | Acceso a datos SQL parametrizado (`usuario_repo`, `mesa_repo`, `menu_repo`, `pedido_repo`, `pago_repo`, `auditoria_repo`). |
| `app/services/` | Reglas de negocio, seguridad (`auth_service`), `mesa_service`, `menu_service`, `pedido_service`, `caja_service`, `auditoria_service` y `event_bus`. |
| `app/ui/` | `AppController`, tema visual (`theme.py`), componentes reutilizables (`components/`) y vistas filtradas por rol (`views/`). |

### Estructura de carpetas

```text
Gestion_de_pedidos/
├── main.py
├── Iniciar_Restaurante.bat
├── GestionDePedidos.spec
├── app/
│   ├── config.py
│   ├── domain/
│   │   ├── enums.py
│   │   ├── exceptions.py
│   │   └── models.py
│   ├── data/
│   │   ├── database.py
│   │   ├── schema.py
│   │   └── repositories/
│   ├── services/
│   │   ├── auditoria_service.py
│   │   ├── auth_service.py
│   │   ├── caja_service.py
│   │   ├── event_bus.py
│   │   ├── menu_service.py
│   │   ├── mesa_service.py
│   │   └── pedido_service.py
│   └── ui/
│       ├── app_controller.py
│       ├── theme.py
│       ├── assets/
│       ├── components/
│       └── views/
├── data/
│   └── restaurante.db   # (ignorada en git; se genera al iniciar)
├── screenshots/
└── test/
    └── verificar_sistema.py
```

---

## Base de datos y diagrama

El modelo relacional en SQLite (`app/data/schema.py`) usa **UUIDv4** como clave primaria (`TEXT PRIMARY KEY`), está diseñado en **4FN**, aplica **borrado lógico** (`activo = 0` o estado `ANULADO`) en entidades con historial (`ON DELETE RESTRICT`) e índices como `ux_pedido_activo_mesa` para garantizar a nivel de BD un solo pedido activo por mesa.

### Diagrama entidad-relación y flujo (Mermaid)

<!-- Si luego exportas el diagrama como imagen, colócalo en: ./docs/diagrama-arquitectura.png -->
<!-- ![Diagrama de arquitectura](./docs/diagrama-arquitectura.png) -->

```mermaid
erDiagram
    USUARIOS ||--o{ PEDIDOS : "registra (mozo_id)"
    USUARIOS ||--o{ PEDIDOS : "anula (anulado_por)"
    USUARIOS ||--o{ PAGOS : "cobra (cajero_id)"
    USUARIOS ||--o{ DETALLE_PEDIDOS : "actualiza (actualizado_por)"
    USUARIOS ||--o{ AUDITORIA_EVENTOS : "genera (usuario_id)"

    MESAS ||--o{ PEDIDOS : "tiene (mesa_id)"
    CATEGORIAS ||--o{ PLATOS : "agrupa (categoria_id)"
    PEDIDOS ||--o{ DETALLE_PEDIDOS : "contiene (pedido_id)"
    PLATOS ||--o{ DETALLE_PEDIDOS : "referenciado en (plato_id)"
    PEDIDOS ||--o| PAGOS : "se liquida con (pedido_id)"

    USUARIOS {
        TEXT id PK
        TEXT username UK
        TEXT nombres
        TEXT apellidos
        TEXT rol "ADMIN | CAJERO | MOZO | COCINA"
        INTEGER activo
    }
    MESAS {
        TEXT id PK
        INTEGER numero UK
        INTEGER capacidad
        TEXT ubicacion
        TEXT estado "DISPONIBLE | OCUPADA | POR_COBRAR"
        INTEGER version
    }
    CATEGORIAS {
        TEXT id PK
        TEXT nombre UK
        INTEGER orden_visual
        INTEGER activo
    }
    PLATOS {
        TEXT id PK
        TEXT categoria_id FK
        TEXT nombre
        REAL precio
        INTEGER disponible
        INTEGER stock
    }
    PEDIDOS {
        TEXT id PK
        TEXT mesa_id FK
        TEXT mozo_id FK
        TEXT estado "REGISTRADO | EN_PREPARACION | LISTO | ENTREGADO | PAGADO | ANULADO"
        REAL descuento
        INTEGER version
    }
    DETALLE_PEDIDOS {
        TEXT id PK
        TEXT pedido_id FK
        TEXT plato_id FK
        INTEGER cantidad
        REAL precio_unitario
        TEXT estado
    }
    PAGOS {
        TEXT id PK
        TEXT pedido_id FK
        TEXT cajero_id FK
        TEXT metodo_pago "EFECTIVO | TARJETA | TRANSFERENCIA | YAPE_PLIN"
        REAL monto_total
        REAL monto_recibido
    }
    AUDITORIA_EVENTOS {
        TEXT id PK
        TEXT usuario_id FK
        TEXT rol_usuario
        TEXT entidad
        TEXT entidad_id
        TEXT accion
        TEXT creado_en
    }
```

---

## Capturas de pantalla

### Pantalla principal (Inicio de sesión)
![Pantalla principal - Inicio de sesión](screenshots/Pantalla_principal.png)

### Vistas del rol Administrador

| Salón y Mesas | Toma de Pedidos |
| :---: | :---: |
| ![Admin - Salón y mesas](screenshots/view_admin_salon%20y%20mesas.png) | ![Admin - Toma de pedidos](screenshots/view_admin_toma%20de%20pedidos.png) |

| Monitor de Cocina | Caja y Cobros |
| :---: | :---: |
| ![Admin - Monitor de cocina](screenshots/view_admin_monitor%20de%20cocina.png) | ![Admin - Caja y cobros](screenshots/view_admin_caja%20y%20cobros.png) |

| Menú y Catálogo | Mesas y Usuarios |
| :---: | :---: |
| ![Admin - Menú y catálogo](screenshots/view_admin_menu%20y%20catalogo.png) | ![Admin - Mesas y usuarios](screenshots/view_admin_mesas%20y%20usuarios.png) |

#### Auditoría del sistema
![Admin - Auditoría](screenshots/view_admin_auditoria.png)

### Vistas por rol operativo

| Vista Mozo | Vista Cocina | Vista Cajero |
| :---: | :---: | :---: |
| ![Vista Mozo](screenshots/view_mozo.png) | ![Vista Cocina](screenshots/view_cocina.png) | ![Vista Cajero](screenshots/view_cajero.png) |

---

## Configuración local

### Requisitos
- Python 3.10 o superior (con soporte para `tkinter` y `sqlite3`).
- Dependencias opcionales/de interfaz: `Pillow` (para renderizado de iconos e imágenes de fondo).

### Pasos para ejecutar

1. **Clonar el repositorio:**
   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd Gestion_de_pedidos
   ```

2. **Crear y activar un entorno virtual:**
   ```bash
   python -m venv .venv
   # Windows PowerShell
   .venv\Scripts\Activate.ps1
   ```

3. **Instalar dependencias (si necesitas iconos/imágenes de fondo o empaquetar):**
   ```bash
   pip install pillow pyinstaller
   ```

4. **Ejecutar la aplicación:**
   ```bash
   python main.py
   ```
   O en Windows, hacer doble clic en `Iniciar_Restaurante.bat`.

### Parámetros de configuración

Este proyecto **no utiliza archivos `.env` con API keys ni tokens externos**; la configuración se centraliza en `AppConfig` dentro de `app/config.py`. Si decides parametrizar por entorno en el futuro, estos son los nombres de ejemplo equivalentes:

| Parámetro en `AppConfig` | Variable de ejemplo | Descripción |
| --- | --- | --- |
| `db_path` | `APP_DB_PATH` | Ruta al archivo SQLite (por defecto `data/restaurante.db`). |
| `busy_timeout_ms` | `APP_DB_BUSY_TIMEOUT_MS` | Tiempo de espera de bloqueo en milisegundos (`5000`). |
| `timeout_conexion_segundos` | `APP_DB_TIMEOUT_SECONDS` | Timeout de conexión SQLite en segundos (`5.0`). |
| `iteraciones_pbkdf2` | `APP_PBKDF2_ITERATIONS` | Iteraciones de `PBKDF2-HMAC-SHA256` para contraseñas (`200000`). |
| `incluir_datos_prueba` | `APP_SEED_DEMO_DATA` | Activa la semilla idempotente de usuarios, mesas y platos iniciales. |
| `intervalo_refresco_cocina_ms` | `APP_KITCHEN_REFRESH_MS` | Intervalo de actualización del monitor de cocina en ms (`8000`). |

> **Nota sobre la base de datos:** Al iniciar por primera vez, `inicializar_base_datos()` crea automáticamente `data/restaurante.db` y carga datos ficticios de demostración (si `incluir_datos_prueba` está en `True`). No subas tu archivo `data/restaurante.db` ni archivos temporales (`*.db-wal`, `*.db-shm`, `*.rar`) a Git.

---

## Empaquetado (Windows)

Para generar el ejecutable con PyInstaller usando la configuración incluida:

```bash
pyinstaller GestionDePedidos.spec
```

El resultado se genera en `dist/GestionDePedidos.exe` (carpeta ignorada por `.gitignore`).
