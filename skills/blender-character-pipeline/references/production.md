# Producción de personajes jugables

## Definir el contrato

Determinar o inferir antes de importar:

- motor y formato de entrega;
- estilo visual y altura objetivo;
- presupuesto de triángulos y materiales;
- acciones obligatorias;
- necesidad de root motion;
- licencia y procedencia del activo fuente.

Si el proyecto no define presupuesto, usar como punto de partida 60 000 triángulos, 12 materiales, 1.8 m de altura y los clips `Idle`, `Walk`, `Run`, `Attack`, `Dodge`, `Hit`, `Death`. Presentar estos valores como valores iniciales, no como requisitos universales.

## Preparar desde un activo fuente

1. Confirmar que FBX, GLB, GLTF u OBJ esté dentro de una raíz permitida.
2. Ejecutar `blender_import_asset` con `dry_run=true`.
3. Revisar formato, ruta y efecto; importar con `dry_run=false`.
4. Identificar una armadura y sus mallas.
5. Ejecutar la validación inicial.
6. Normalizar altura, centro y suelo primero en simulación y luego de forma efectiva.
7. Mapear nombres originales a acciones canónicas sin inventar clips inexistentes.
8. Validar de nuevo con el presupuesto del proyecto.
9. Simular la exportación GLB con la armadura elegida.
10. Exportar a una ruta nueva e informar el resultado.

## Producción desde cero

La versión actual del MCP no esculpe, genera retopología, pinta texturas, crea pesos ni anima un humano realista desde cero. Cuando no exista un activo fuente:

1. redactar una ficha de personaje y requisitos técnicos;
2. decidir si se modelará manualmente, se adquirirá un activo con licencia compatible o se ampliará el MCP;
3. no descargar ni incorporar modelos sin comprobar licencia;
4. retomar el flujo automático cuando exista FBX, GLB, GLTF u OBJ.

## Calidad visual y técnica

- Evitar escalas extremas y orígenes alejados del personaje.
- Mantener una sola armadura de exportación claramente identificada.
- Reducir materiales redundantes antes de sacrificar geometría visible.
- Preservar nombres de huesos si el juego ya depende de ellos.
- No renombrar acciones hasta disponer de un mapeo completo y sin colisiones.
- Mantener el `.blend` fuente, el GLB exportado y la licencia como artefactos separados.

## Entrega

Informar:

- archivo fuente procesado;
- armadura seleccionada;
- altura, triángulos y materiales;
- acciones incluidas y ausentes;
- archivo GLB generado;
- advertencias pendientes;
- prueba recomendada dentro del motor.
