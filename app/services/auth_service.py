"""Servicio de autenticación, sesiones activas, RBAC y gestión de usuarios."""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import secrets
import threading

from app.data.database import DatabaseManager
from app.data.repositories.usuario_repo import UsuarioRepository
from app.domain.enums import EventoDominio, RolUsuario
from app.domain.exceptions import (
    ErrorAutenticacion,
    ErrorAutorizacion,
    ErrorValidacion,
)
from app.domain.models import SesionActiva, Usuario
from app.services._errores import traducir_errores_datos
from app.services.auditoria_service import AuditoriaService
from app.services.event_bus import EventBus


ITERACIONES_PBKDF2 = 200_000
LONGITUD_MINIMA_PASSWORD = 6


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _validar_texto_obligatorio(valor: str, nombre_campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorValidacion(f"El campo '{nombre_campo}' es obligatorio.")
    return valor.strip()


def _validar_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < LONGITUD_MINIMA_PASSWORD:
        raise ErrorValidacion(
            f"La contraseña debe tener al menos {LONGITUD_MINIMA_PASSWORD} caracteres."
        )
    return password


class AuthService:
    """Controla el inicio de sesión obligatorio, PBKDF2-HMAC-SHA256 y autorización RBAC."""

    def __init__(
        self,
        db: DatabaseManager,
        usuario_repo: UsuarioRepository,
        auditoria_service: AuditoriaService,
        event_bus: EventBus | None = None,
        iteraciones_pbkdf2: int = ITERACIONES_PBKDF2,
    ) -> None:
        self._db = db
        self._usuario_repo = usuario_repo
        self._auditoria = auditoria_service
        self._event_bus = event_bus
        self._iteraciones_pbkdf2 = iteraciones_pbkdf2
        self._lock = threading.RLock()
        self._sesion_activa: SesionActiva | None = None

    @property
    def sesion_activa(self) -> SesionActiva | None:
        """Retorna la sesión activa actual o None si no se ha iniciado sesión."""
        with self._lock:
            return self._sesion_activa

    def derivar_password(self, password_plano: str) -> tuple[str, str]:
        """Deriva hash PBKDF2-HMAC-SHA256 con salt aleatorio por usuario."""
        _validar_password(password_plano)
        salt = secrets.token_hex(16)
        hash_hex = hashlib.pbkdf2_hmac(
            "sha256",
            password_plano.encode("utf-8"),
            salt.encode("utf-8"),
            self._iteraciones_pbkdf2,
        ).hex()
        return hash_hex, salt

    def verificar_password(
        self,
        password_plano: str,
        password_hash: str,
        password_salt: str,
    ) -> bool:
        """Verifica una contraseña en tiempo constante usando hmac.compare_digest."""
        if not password_plano or not password_hash or not password_salt:
            return False
        calculado = hashlib.pbkdf2_hmac(
            "sha256",
            password_plano.encode("utf-8"),
            password_salt.encode("utf-8"),
            self._iteraciones_pbkdf2,
        ).hex()
        return hmac.compare_digest(calculado, password_hash)

    def login(self, username: str, password: str) -> SesionActiva:
        """Autentica al usuario, abre sesión activa y registra auditoría de acceso."""
        usuario_limpio = username.strip() if isinstance(username, str) else ""
        if not usuario_limpio or not isinstance(password, str) or not password:
            raise ErrorAutenticacion("Debe ingresar usuario y contraseña.")

        with traducir_errores_datos():
            fila = self._usuario_repo.obtener_por_username(usuario_limpio)

        if fila is None:
            self._auditoria.registrar(
                entidad="seguridad",
                accion="LOGIN_FALLIDO",
                usuario_id=None,
                rol_usuario=None,
                detalle=f"Intento fallido con usuario inexistente '{usuario_limpio}'.",
            )
            raise ErrorAutenticacion("Usuario o contraseña incorrectos.")

        if not bool(fila["activo"]):
            self._auditoria.registrar(
                entidad="seguridad",
                accion="LOGIN_FALLIDO",
                usuario_id=str(fila["id"]),
                rol_usuario=str(fila["rol"]),
                entidad_id=str(fila["id"]),
                detalle="Intento de acceso con cuenta desactivada.",
            )
            raise ErrorAutenticacion("La cuenta de usuario se encuentra desactivada.")

        if not self.verificar_password(
            password,
            str(fila["password_hash"]),
            str(fila["password_salt"]),
        ):
            self._auditoria.registrar(
                entidad="seguridad",
                accion="LOGIN_FALLIDO",
                usuario_id=str(fila["id"]),
                rol_usuario=str(fila["rol"]),
                entidad_id=str(fila["id"]),
                detalle="Contraseña incorrecta.",
            )
            raise ErrorAutenticacion("Usuario o contraseña incorrectos.")

        usuario = Usuario.from_row(fila)
        sesion = SesionActiva(usuario=usuario, iniciada_en=_ahora_iso())
        with self._lock:
            self._sesion_activa = sesion

        self._auditoria.registrar(
            entidad="seguridad",
            accion="LOGIN_EXITOSO",
            usuario_id=usuario.id,
            rol_usuario=usuario.rol,
            entidad_id=usuario.id,
            detalle=f"Inicio de sesión de '{usuario.username}'.",
        )
        return sesion

    def logout(self) -> None:
        """Cierra la sesión activa actual y registra el evento en auditoría."""
        with self._lock:
            sesion_previa = self._sesion_activa
            self._sesion_activa = None

        if sesion_previa is not None:
            self._auditoria.registrar(
                entidad="seguridad",
                accion="LOGOUT",
                usuario_id=sesion_previa.usuario_id,
                rol_usuario=sesion_previa.rol,
                entidad_id=sesion_previa.usuario_id,
                detalle=f"Cierre de sesión de '{sesion_previa.usuario.username}'.",
            )

    def requerir_sesion(self) -> SesionActiva:
        """Valida que exista sesión activa y que el usuario continúe activo en BD."""
        with self._lock:
            sesion = self._sesion_activa
        if sesion is None:
            raise ErrorAutenticacion(
                "Debe iniciar sesión para realizar esta operación."
            )

        with traducir_errores_datos():
            fila = self._usuario_repo.obtener_por_id(sesion.usuario_id)

        if fila is None or not bool(fila["activo"]):
            with self._lock:
                self._sesion_activa = None
            raise ErrorAutenticacion(
                "La sesión ya no es válida porque el usuario fue desactivado."
            )

        usuario_actual = Usuario.from_row(fila)
        if usuario_actual != sesion.usuario:
            sesion = SesionActiva(usuario=usuario_actual, iniciada_en=sesion.iniciada_en)
            with self._lock:
                self._sesion_activa = sesion
        return sesion

    def requerir_rol(
        self,
        *roles_permitidos: RolUsuario,
        entidad: str = "sistema",
        accion: str = "ACCESO",
    ) -> SesionActiva:
        """Verifica sesión activa y autorización por rol; audita accesos denegados."""
        sesion = self.requerir_sesion()
        if roles_permitidos and sesion.rol not in roles_permitidos:
            permitidos_txt = ", ".join(r.value for r in roles_permitidos)
            self._auditoria.registrar(
                entidad=entidad,
                accion="ACCESO_DENEGADO",
                usuario_id=sesion.usuario_id,
                rol_usuario=sesion.rol,
                detalle=(
                    f"Acción '{accion}' rechazada para rol '{sesion.rol.value}'. "
                    f"Roles permitidos: {permitidos_txt}."
                ),
            )
            raise ErrorAutorizacion(
                f"Su rol ({sesion.rol.value}) no tiene permiso para ejecutar '{accion}'."
            )
        return sesion

    # ------------------------------------------------------------------
    # Gestión administrativa de usuarios (solo ADMIN_CAJERO)
    # ------------------------------------------------------------------

    def listar_usuarios(
        self,
        *,
        rol: RolUsuario | None = None,
        solo_activos: bool | None = None,
        busqueda: str | None = None,
    ) -> list[Usuario]:
        """Lista usuarios del sistema (solo ADMIN_CAJERO)."""
        self.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="usuarios",
            accion="LISTAR_USUARIOS",
        )
        with traducir_errores_datos():
            filas = self._usuario_repo.listar(
                rol=rol.value if rol is not None else None,
                solo_activos=solo_activos,
                busqueda=busqueda,
            )
        return [Usuario.from_row(fila) for fila in filas]

    def crear_usuario(
        self,
        *,
        username: str,
        nombres: str,
        apellidos: str,
        password: str,
        rol: RolUsuario,
    ) -> Usuario:
        """Crea un usuario nuevo validando nombres/apellidos y hash PBKDF2."""
        sesion = self.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="usuarios",
            accion="CREAR_USUARIO",
        )
        username_ok = _validar_texto_obligatorio(username, "username")
        if " " in username_ok:
            raise ErrorValidacion("El nombre de usuario no puede contener espacios.")
        nombres_ok = _validar_texto_obligatorio(nombres, "nombres")
        apellidos_ok = _validar_texto_obligatorio(apellidos, "apellidos")
        password_hash, password_salt = self.derivar_password(password)

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila = self._usuario_repo.crear(
                    username=username_ok,
                    nombres=nombres_ok,
                    apellidos=apellidos_ok,
                    password_hash=password_hash,
                    password_salt=password_salt,
                    rol=rol.value,
                    conexion=conn,
                )
                creado = Usuario.from_row(fila)
                self._auditoria.registrar(
                    entidad="usuarios",
                    accion="CREAR_USUARIO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=creado.id,
                    estado_nuevo=creado.rol.value,
                    detalle=f"Usuario '{creado.username}' ({creado.nombre_mostrar}) creado.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.USUARIO_ACTUALIZADO, {"usuario_id": creado.id}
            )
        return creado

    def actualizar_usuario(
        self,
        usuario_id: str,
        *,
        nombres: str,
        apellidos: str,
        rol: RolUsuario,
    ) -> Usuario:
        """Actualiza nombres, apellidos y rol de un usuario."""
        sesion = self.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="usuarios",
            accion="ACTUALIZAR_USUARIO",
        )
        nombres_ok = _validar_texto_obligatorio(nombres, "nombres")
        apellidos_ok = _validar_texto_obligatorio(apellidos, "apellidos")
        if usuario_id == sesion.usuario_id and rol != RolUsuario.ADMIN_CAJERO:
            raise ErrorValidacion(
                "No puede quitarse a sí mismo el rol de Administrador/Cajero."
            )

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                previo = self._usuario_repo.obtener_por_id(usuario_id, conexion=conn)
                fila = self._usuario_repo.actualizar_datos(
                    usuario_id,
                    nombres=nombres_ok,
                    apellidos=apellidos_ok,
                    rol=rol.value,
                    conexion=conn,
                )
                actualizado = Usuario.from_row(fila)
                self._auditoria.registrar(
                    entidad="usuarios",
                    accion="ACTUALIZAR_USUARIO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizado.id,
                    estado_anterior=str(previo["rol"]) if previo else None,
                    estado_nuevo=actualizado.rol.value,
                    detalle=f"Datos actualizados para '{actualizado.username}'.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.USUARIO_ACTUALIZADO, {"usuario_id": actualizado.id}
            )
        return actualizado

    def cambiar_password(self, usuario_id: str, nueva_password: str) -> None:
        """Restablece la contraseña de un usuario (solo ADMIN_CAJERO)."""
        sesion = self.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="usuarios",
            accion="CAMBIAR_PASSWORD",
        )
        password_hash, password_salt = self.derivar_password(nueva_password)
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                self._usuario_repo.actualizar_credenciales(
                    usuario_id,
                    password_hash=password_hash,
                    password_salt=password_salt,
                    conexion=conn,
                )
                self._auditoria.registrar(
                    entidad="usuarios",
                    accion="CAMBIAR_PASSWORD",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=usuario_id,
                    detalle="Contraseña actualizada mediante PBKDF2-HMAC-SHA256.",
                    conexion=conn,
                )

    def cambiar_estado_activo_usuario(
        self,
        usuario_id: str,
        *,
        activo: bool,
    ) -> Usuario:
        """Aplica borrado lógico (`activo = False`) o reactivación de un usuario."""
        sesion = self.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="usuarios",
            accion="CAMBIAR_ACTIVO_USUARIO",
        )
        if not activo and usuario_id == sesion.usuario_id:
            raise ErrorValidacion("No puede desactivar su propia cuenta activa.")

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                previo = self._usuario_repo.obtener_por_id(usuario_id, conexion=conn)
                fila = self._usuario_repo.cambiar_estado_activo(
                    usuario_id,
                    activo=activo,
                    conexion=conn,
                )
                actualizado = Usuario.from_row(fila)
                self._auditoria.registrar(
                    entidad="usuarios",
                    accion="DESACTIVAR_USUARIO" if not activo else "REACTIVAR_USUARIO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizado.id,
                    estado_anterior=(
                        "ACTIVO" if previo and bool(previo["activo"]) else "INACTIVO"
                    ),
                    estado_nuevo="ACTIVO" if actualizado.activo else "INACTIVO",
                    detalle=f"Estado de '{actualizado.username}' actualizado.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.USUARIO_ACTUALIZADO, {"usuario_id": actualizado.id}
            )
        return actualizado
