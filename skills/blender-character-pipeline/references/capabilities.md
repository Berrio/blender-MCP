# Capacidades de blender-MCP 0.3

## Lectura segura

| Herramienta | Resultado |
|---|---|
| `blender_status` | Conexión, versión y operaciones del puente |
| `blender_scene_summary` | Estado del archivo, objetos, armaduras, mallas y acciones |
| `blender_list_objects` | Objetos filtrados por tipo |
| `blender_validate_character` | Rig, clips, límites, materiales, dimensiones y problemas |

## Mutaciones disponibles

| Herramienta | Cambio permitido |
|---|---|
| `blender_create_humanoid_character` | Generar `ether-forger` o `ether-forger-v2`, sus rigs, materiales y siete acciones |
| `blender_import_asset` | Importar FBX, GLB, GLTF u OBJ permitido |
| `blender_normalize_character` | Altura, centro horizontal y contacto con el suelo |
| `blender_rename_actions` | Renombrar acciones con detección de colisiones |
| `blender_export_character_glb` | Exportar armadura, mallas y animaciones a GLB |

Todas las mutaciones empiezan con `dry_run=true`. Importar, normalizar y renombrar pueden crear un checkpoint cuando el `.blend` está guardado.

## Fuera del alcance actual

- esculpir o generar humanos fotorrealistas; V2 produce un héroe semirrealista optimizado para juego;
- retopología y UV;
- pintar mapas PBR complejos o realizar baking de alta a baja resolución;
- crear, borrar o reordenar huesos;
- weight painting y reparación de deformaciones;
- editar keyframes, curvas o root motion;
- retargeting entre esqueletos;
- decidir lógica, navegación o orientación del motor de juego.

Ante uno de estos casos, diagnosticar con los datos disponibles y proponer una herramienta MCP de alto nivel, con parámetros validados, simulación y prueba de integración. No añadir una operación genérica para ejecutar código.
