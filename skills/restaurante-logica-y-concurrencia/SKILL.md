---
name: restaurante-logica-y-concurrencia
description: Define en Python con enfoque modular las reglas de negocio, autenticación y roles, ciclo de vida de mesas y pedidos, validación de datos y manejo seguro de concurrencia y estados en el sistema de restaurante.
---

# Lógica de Negocio, Roles y Concurrencia Modular en Python

## Objetivo
Establecer en Python las reglas del dominio gastronómico, el control de acceso por rol, la validación de datos y el manejo seguro de estados y concurrencia entre flujos del sistema dentro de una arquitectura modular en capas.

## Alcance y Responsabilidades
- Estructurar la lógica de negocio y control de acceso en módulos de servicios separados de la interfaz en Tkinter y de los módulos de acceso a datos en SQLite.
- Diseñar en Python el inicio de sesión y los permisos diferenciados para los roles principales del restaurante: administrador/cajero, mozo y cocina.
- Modelar el ciclo de vida de las mesas (disponible, ocupada, por cobrar/cerrada) y de los pedidos/ítems (registrado, en preparación, listo, entregado, pagado o anulado).
- Validar reglas de negocio en Python antes de persistir: campos obligatorios, formatos, montos, cantidades, disponibilidad de platos y transiciones de estado válidas.
- Definir cómo se coordinan las acciones concurrentes o sucesivas entre flujos o vistas (por ejemplo, un mozo agregando ítems, cocina actualizando estados y caja cerrando cuenta) evitando estados inconsistentes o bloqueos de base de datos.
- Preservar la trazabilidad de quién realizó cada acción clave (creación de pedido, cambio de estado en cocina, cobro o anulación).

## Reglas Obligatorias
- Todo el código de reglas de negocio, autenticación y control de estados debe implementarse en Python en módulos separados, permitiendo modificar reglas sin romper la interfaz gráfica ni la capa de datos.
- Validar tanto en la capa de negocio como apoyarse en las restricciones de la base de datos; nunca confiar únicamente en la interfaz ni reemplazar consultas parametrizadas por validaciones.
- Impedir transiciones inválidas (por ejemplo, cobrar una mesa sin pedidos activos o marcar como listo un pedido cancelado).
- Mantener transacciones breves y bien delimitadas para reducir el riesgo de contención o bloqueo sobre la base de datos.
- Propagar o traducir los errores de forma comprensible para la interfaz sin ocultar fallos críticos ni dejar operaciones a medias.