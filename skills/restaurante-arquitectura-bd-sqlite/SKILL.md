---
name: restaurante-arquitectura-bd-sqlite
description: Define la persistencia modular en Python con SQLite, el modelo relacional, las restricciones de integridad, las consultas parametrizadas, las transacciones atómicas, el borrado lógico y en cascada, y el manejo de errores para el sistema de pedidos de restaurante.
---

# Arquitectura de Base de Datos y Persistencia Modular en Python (SQLite)

## Objetivo
Diseñar y estructurar una capa de acceso a datos modular en Python con SQLite, sólida, segura y mantenible para un sistema de gestión de pedidos de restaurante, respetando la separación en capas, el control explícito de transacciones y la integridad referencial.

## Alcance y Responsabilidades
- Organizar la persistencia en módulos propios dentro de una capa de acceso a datos en Python (por ejemplo: conexión/esquema y repositorios o módulos de datos por entidad), sin API externa ni servidor separado.
- Definir el esquema relacional y las relaciones entre entidades del dominio: usuarios y roles, mesas, categorías/platos de la carta, pedidos, detalle de pedidos y pagos/cierres.
- Aplicar restricciones de integridad a nivel de base de datos: identificadores primarios, unicidad donde corresponda, claves foráneas y reglas de validación (como cantidades positivas, precios no negativos, estados permitidos y textos no vacíos).
- Gestionar adecuadamente tanto la eliminación lógica (mediante estados o marcas de inactivo/anulado para conservar historial contable, de ventas o auditoría) como la eliminación física en cascada (`CASCADE` en claves foráneas o borrado coordinado en una misma transacción) cuando corresponda eliminar registros dependientes de forma definitiva.
- Garantizar que toda lectura o escritura en Python que incorpore valores externos utilice consultas parametrizadas en lugar de construir sentencias concatenando entradas del usuario.
- Agrupar operaciones relacionadas en transacciones atómicas para que se confirmen completas o se reviertan en su totalidad ante cualquier fallo.
- Gestionar errores de integridad, errores operativos de conexión o bloqueo, y el cierre ordenado de conexiones y cursores.

## Reglas Obligatorias
- Todo el código de persistencia y acceso a datos debe estar escrito en Python dentro de módulos dedicados a datos, aislado de la interfaz gráfica y de la lógica de negocio.
- Evitar concentrar todo el proyecto en un solo archivo o mezclar consultas SQL dentro de componentes de Tkinter.
- Nunca concatenar texto o variables ingresadas por el usuario para armar instrucciones SQL.
- Distinguir con criterio entre borrado lógico (cuando se requiere conservar trazabilidad o historial, como pedidos cobrados o registros auditables) y borrado físico en cascada (cuando se elimina un registro padre y sus hijos dependientes de forma controlada y atómica).
- Toda operación compuesta (como crear un pedido con sus ítems, actualizar disponibilidad/stock, aplicar un borrado en cascada o cobrar y liberar una mesa) debe ejecutarse dentro de una unidad transaccional con confirmación o reversión clara.
- Si una actualización o eliminación no afecta filas por un identificador inexistente, tratarlo de forma explícita y controlada.
- Cerrar siempre los recursos de base de datos al finalizar su uso, incluso cuando ocurran excepciones.
- Usar exclusivamente datos ficticios o de prueba en el esquema inicial y semillas, sin información personal real.