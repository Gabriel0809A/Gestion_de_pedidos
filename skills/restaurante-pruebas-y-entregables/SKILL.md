---
name: restaurante-pruebas-y-entregables
description: Guía la ejecución de pruebas funcionales, de integridad y persistencia, y organiza las evidencias y entregables técnicos del proyecto final.
---

# Pruebas, Evidencias y Entregables del Proyecto

## Objetivo
Verificar el correcto funcionamiento del sistema mediante pruebas reproducibles y estructurar de forma completa los entregables solicitados para la sustentación del proyecto.

## Alcance y Responsabilidades
- Diseñar y ejecutar pruebas de casos válidos (registros, consultas, actualizaciones de estado y cobros), datos inválidos (valores negativos, campos vacíos, duplicados o transiciones prohibidas) y registros inexistentes.
- Comprobar explícitamente que ante un error en una operación compuesta se revierte la transacción completa y no quedan cambios parciales.
- Verificar la persistencia real de los datos cerrando la aplicación, abriendo una nueva sesión/conexión y comprobando que los cambios permanecen guardados.
- Preparar la documentación y evidencias correspondientes a: aplicación funcional, código fuente organizado, base de datos y diagrama entidad-relación, informe técnico, evidencias de pruebas.

## Reglas Obligatorias
- No incluir información personal real en bases de datos de prueba, capturas ni reportes.
- Documentar tanto el resultado esperado como el resultado obtenido en cada prueba, incluyendo capturas o registros verificables.
- Verificar que el proyecto cuente con una guía clara de entorno y ejecución para poder correrlo sin contratiempos durante la evaluación y la demostración.

## Entregables Esperados de Esta Skill
- Conjunto de pruebas ejecutadas y verificadas con evidencias claras.
- Estructura ordenada de archivos y documentacion lista para entregar.