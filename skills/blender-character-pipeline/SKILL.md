---
name: blender-character-pipeline
description: Diagnosticar, reparar, preparar y producir personajes de videojuegos mediante el servidor local blender-character-pipeline MCP. Usar cuando Codex trabaje con personajes en escenas .blend o activos FBX, GLB, GLTF u OBJ; cuando deba revisar rigs, mallas, escala, orientación, acciones o exportaciones; cuando un ataque mire hacia atrás, una animación no se reproduzca o un enemigo parezca inmóvil; y cuando deba convertir un modelo fuente en un personaje GLB validado para un motor de juego.
---

# Blender Character Pipeline

Operar Blender mediante las herramientas estructuradas de `blender-character-pipeline`. Separar siempre un defecto del activo de un defecto del motor de juego.

## Reglas operativas

1. Empezar con `blender_status`. Si el puente no responde, explicar cómo iniciar el add-on y no simular resultados.
2. Inspeccionar con `blender_scene_summary`, `blender_list_objects` y `blender_validate_character` antes de modificar.
3. Si el usuario solo pide diagnosticar, revisar o explicar, no ejecutar mutaciones.
4. Ejecutar toda mutación primero con `dry_run=true`. Revisar el plan y repetir con `dry_run=false` solo cuando la petición autorice el cambio.
5. Mantener `create_checkpoint=true` cuando la herramienta lo admita. No sobrescribir el activo fuente.
6. Restringir entradas y salidas a las raíces configuradas por `BLENDER_MCP_WORKSPACE_ROOTS`.
7. No ejecutar Python arbitrario ni eludir el conjunto de operaciones permitido por el puente.
8. No afirmar que se repararon curvas, pesos, huesos o geometría cuando ninguna herramienta disponible realizó esa operación.
9. Conservar autor, procedencia y licencia de cualquier modelo, textura o animación externa.

## Elegir el flujo

- Para fallos existentes, leer [references/repair.md](references/repair.md) y seguir su diagnóstico por capas.
- Para preparar o producir un personaje jugable desde un activo fuente, leer [references/production.md](references/production.md).
- Para conocer exactamente qué puede automatizar la versión actual, leer [references/capabilities.md](references/capabilities.md) antes de prometer una reparación.

## Establecer la línea base

1. Comprobar conexión y capacidades con `blender_status`.
2. Obtener escena, archivo guardado, armaduras, mallas y acciones con `blender_scene_summary`.
3. Enumerar `ARMATURE` y `MESH` si existe ambigüedad.
4. Validar el personaje indicando la armadura y los clips requeridos por el juego.
5. Registrar problemas antes de cualquier cambio para poder comparar el resultado.

No preguntar por datos que puedan descubrirse en la escena. Solicitar decisión del usuario únicamente cuando haya varias armaduras candidatas, falte el activo fuente o el destino del juego cambie materialmente el contrato.

## Aplicar reparaciones compatibles

- Corregir altura, centro horizontal y contacto con el suelo mediante `blender_normalize_character`.
- Corregir el contrato de clips mediante `blender_rename_actions` con nombres estables y sin colisiones.
- Reimportar solo cuando el archivo fuente sea el correcto y la escena actual no contenga trabajo que deba preservarse.
- Validar después de cada grupo de cambios.
- Si el defecto requiere editar claves, pesos, huesos, materiales o topología, entregar un diagnóstico preciso y proponer ampliar el MCP con una operación de alto nivel; no usar ejecución arbitraria como atajo.

## Producir un personaje jugable

Tratar “producir” como generar `ether-forger` (compacto), `ether-forger-v2` (semirrealista) o convertir un activo adquirido legítimamente en un paquete listo para integración: crear o importar, identificar rig, normalizar, establecer contrato de acciones, validar presupuesto y exportar. No presentar la versión actual como generador de escultura humana fotorrealista desde cero.

Usar como contrato base de acciones `Idle`, `Walk`, `Run`, `Attack`, `Dodge`, `Hit` y `Death`, adaptándolo si el juego ya define otro. Exportar con `blender_export_character_glb` a una ruta nueva y con animaciones incluidas.

## Criterios de salida

Dar por terminado el trabajo solo cuando:

- el puente siga conectado;
- exista una única armadura objetivo claramente identificada;
- no falten acciones obligatorias;
- triángulos y materiales respeten el presupuesto acordado;
- altura, centro y suelo sean coherentes;
- la validación posterior no introduzca errores nuevos;
- la exportación GLB exista en la ruta aprobada;
- se informe qué se cambió, qué quedó fuera del alcance y qué debe comprobarse dentro del motor.

Para errores de orientación o enemigos inmóviles, exigir una prueba en el motor después de validar el activo. Blender certifica el contenido exportado; no certifica selección de objetivos, máquinas de estados, navegación ni rotación del controlador del juego.
