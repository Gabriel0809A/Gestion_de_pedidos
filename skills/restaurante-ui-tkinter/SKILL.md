---
name: restaurante-ui-tkinter
description: Define en Python con Tkinter el diseño visual, la arquitectura modular de pantallas y la interacción de usuario para un sistema de gestión de pedidos de restaurante.
---

# Diseño y Arquitectura de Interfaz Modular en Python con Tkinter

## Objetivo
Construir en Python con Tkinter una interfaz de escritorio limpia, coherente y funcional para operar el sistema de pedidos de restaurante, organizando las pantallas y componentes en módulos independientes y desacoplados de SQL y de las reglas de negocio.

## Alcance y Responsabilidades
- Diseñar en Python con Tkinter una estructura de navegación clara: pantalla de acceso (login) y vistas o pestañas modulares por responsabilidad (salón/mesas, toma y seguimiento de pedidos, cocina, caja/menú y consulta de estados), separadas en archivos o módulos propios.
- Establecer un sistema visual coherente: paleta cromática sobria y de buen contraste, tipografía legible, espaciados uniformes, tarjetas o paneles definidos, tablas ordenables y badges o indicadores visuales de estado.
- Construir formularios intuitivos para registrar pedidos, agregar o quitar ítems, filtrar comandas, gestionar platos/precios y procesar cobros.
- Proporcionar retroalimentación inmediata al usuario mediante mensajes claros de éxito, advertencia o error, así como confirmaciones ante acciones sensibles.

## Reglas Obligatorias
- Toda la interfaz gráfica debe desarrollarse en Python usando Tkinter, separando las ventanas, vistas, estilos y componentes visuales en módulos propios para poder modificar una pantalla sin romper las demás.
- No escribir sentencias SQL directas ni reglas complejas de negocio dentro de las clases o funciones de las ventanas y widgets.
- Mantener la interfaz receptiva y actualizar los elementos visuales de forma segura en el hilo principal de la aplicación.
- Validar entradas básicas en los formularios antes de enviarlas a la capa de servicio y mostrar mensajes claros si la base de datos o el servicio rechazan una operación.
- Asegurar que las ventanas y componentes se distribuyan de manera ordenada y legible sin elementos cortados ni superpuestos.