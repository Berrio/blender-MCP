# Protocolo del puente Blender

El servidor MCP y el complemento se comunican mediante JSON Lines sobre TCP local. Este contrato es interno y distinto del protocolo MCP que ve el cliente.

## Versión 1.0

Cada conexión transporta una solicitud y una respuesta. El límite predeterminado es 4 MiB.

Solicitud:

```json
{
  "id": "identificador-único",
  "version": "1.0",
  "action": "validate_character",
  "params": {},
  "token": "opcional"
}
```

Respuesta correcta:

```json
{
  "id": "identificador-único",
  "version": "1.0",
  "ok": true,
  "result": {},
  "error": null
}
```

Respuesta de error:

```json
{
  "id": "identificador-único",
  "version": "1.0",
  "ok": false,
  "result": null,
  "error": {
    "code": "armature_not_found",
    "message": "No armature exists in the active scene.",
    "details": {}
  }
}
```

## Acciones permitidas

- `ping`
- `scene_summary`
- `list_objects`
- `validate_character`
- `create_humanoid_character`
- `import_asset`
- `normalize_character`
- `rename_actions`
- `export_character_glb`

No existe una acción genérica para ejecutar código.

## Compatibilidad futura

- Una versión menor puede añadir campos opcionales y acciones nuevas.
- Un cambio incompatible incrementará la versión mayor.
- El complemento rechaza versiones desconocidas con `unsupported_version`.
- Las nuevas acciones deben incorporarse a la lista permitida en ambos extremos y contar con pruebas.
