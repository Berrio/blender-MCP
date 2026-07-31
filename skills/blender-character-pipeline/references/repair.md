# Reparación de personajes

## Diagnóstico por capas

Clasificar el problema antes de modificar:

1. **Escena y objeto:** escala, ubicación, suelo, armadura objetivo o exportación equivocada.
2. **Contrato de animación:** nombres ausentes, duplicados o distintos a los esperados por el juego.
3. **Contenido del clip:** orientación del root, claves, deformación, pesos o huesos.
4. **Integración en el motor:** importación, avatar, mapeo de clips, root motion o ejes.
5. **Lógica de juego:** selección de objetivo, rotación, máquina de estados, percepción o navegación.

Corregir una capa solo cuando haya evidencia de que allí está el defecto.

## Ataque reproducido de espaldas

1. Obtener la armadura y todas las acciones de la escena.
2. Confirmar que `Attack` es el clip exportado y no un nombre distinto o una acción antigua.
3. Comparar el comportamiento de `Idle`, `Walk`, `Run` y `Attack`:
   - Si todos comparten la orientación equivocada, sospechar transformación del objeto o conversión de ejes.
   - Si solo `Attack` apunta al revés, sospechar claves del root o del torso dentro de esa acción.
   - Si el GLB se ve correcto fuera del juego, revisar rotación hacia el objetivo y selección del clip en el motor.
4. Usar normalización o renombrado únicamente si la evidencia coincide con esas reparaciones.
5. Si hacen falta cambios de curvas o huesos, declararlo como operación aún no automatizada y conservar el diagnóstico para implementar una herramienta MCP específica.

No rotar todo el personaje para compensar un solo clip defectuoso: rompería locomoción, cámara o colisiones.

## Enemigo inmóvil

1. Comprobar que existen `Idle`, `Walk` o `Run` y que se exportaron.
2. Validar que el rig y las mallas están presentes.
3. Si los clips faltan o tienen nombres incompatibles, reparar el contrato y exportar de nuevo.
4. Si los clips existen y se reproducen en Blender, escalar el diagnóstico al motor:
   - transición de estado;
   - componente de animación;
   - agente de navegación;
   - destino o rango de detección;
   - velocidad nula;
   - pausa o autoridad de red.

Un enemigo que no se desplaza no implica que su personaje Blender esté roto.

## Deformación o rig defectuoso

Usar la validación para registrar armadura, mallas y huesos. No afirmar que los pesos o la jerarquía se corrigieron: la versión actual no edita weight painting ni estructura ósea. Entregar nombres exactos de los objetos afectados y proponer una operación limitada y verificable para una futura versión del MCP.

## Verificación

Después de cualquier cambio:

1. Repetir `blender_validate_character` con los mismos presupuestos y acciones requeridas.
2. Comparar problemas anteriores y posteriores.
3. Simular la exportación y revisar la selección.
4. Exportar a un archivo nuevo.
5. Pedir una prueba breve en el motor que cubra reposo, locomoción, ataque, impacto y muerte.
