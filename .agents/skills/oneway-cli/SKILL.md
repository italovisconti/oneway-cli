---
name: oneway-cli
description: Usar oneway-cli para consultar órdenes, resumen de cuenta, trackings, alertas y cambios de estado de One Way Cargo desde la terminal. Úsala cuando el usuario pregunte por sus pedidos, trackings, alertas o quiera crearlas o eliminarlas.
license: MIT
compatibility: Requiere Python 3.11+ y acceso a https://onewaycargo.net
---

# OneWay CLI

Usa esta skill cuando el usuario pregunte por sus pedidos, órdenes, trackings,
alertas o cambios de estado de One Way Cargo, o cuando pida crear, previsualizar
o eliminar una alerta.

## Preparación

- Desde el repositorio, el ejecutable es `.venv/bin/ow-cli`; si está instalado
  globalmente, es `ow-cli`.
- Carga las credenciales sin mostrar el archivo:
  `set -a; source .env; set +a`.
- No leas, imprimas ni pegues el contenido de `.env`; está ignorado por Git.
- `ow-cli session-status` indica si hay una sesión local vigente. Los comandos
  protegidos inician sesión automáticamente con las variables de entorno.

## Comandos y flags

### Órdenes

```bash
ow-cli orders --json
ow-cli orders --all --json
ow-cli orders --status "Por Pagar" --json
```

- Por defecto oculta órdenes `Pagado`.
- La salida humana se adapta al ancho de la terminal; en terminales angostas
  usa paneles compactos para no cortar datos.
- `--json` devuelve `{ "orders": [...], "total": "..." }`, con `charges` y
  `repacked_packages` anidados.

### Resumen de cuenta

```bash
ow-cli summary --json
```

Devuelve órdenes activas (excluye `Pagado` y filas de detalle), total general,
el último evento de cada tracking y las alertas en estado `Pendiente`. Úsalo
para preguntas amplias como "¿cómo va todo?".

### Tracking y cambios

```bash
ow-cli track <TRACKING> --json
ow-cli track <TRACKING> --changes --json
```

- `track` devuelve llegada a Miami/Venezuela, peso, dimensiones e historial.
- `--changes` guarda un snapshot local privado (`tracking_snapshots.json` en el
  directorio de configuración) y lo compara con la consulta anterior.
- En `--changes --json`: `result` es el estado actual; `first_check` indica si
  no había snapshot; `new_events` contiene solo movimientos nuevos;
  `changed_fields` lista cambios con `field`, `previous`, `current`; y
  `previous_checked_at` es el timestamp de la comparación anterior.
- La primera consulta con `--changes` guarda la referencia; no hay cambios que
  reportar todavía. En consultas normales sin `--changes` no se guarda snapshot.

### Alertas

```bash
ow-cli alerts <TRACKING> --json
ow-cli alerts --all --json
ow-cli alerts --status Pendiente --json
```

- Sin tracking (o con `--all`) recorre todas las páginas y devuelve todas las
  alertas con `tracking` y `alert_id`.
- `--status` es parcial e insensible a mayúsculas/acentos.
- La tabla humana muestra un prefijo corto del ID; `--json` trae `alert_id`
  completo.

### Crear alertas

```bash
ow-cli create-alert <TRACKING> --type aereo --type compactar --dry-run
ow-cli create-alert <TRACKING> --type aereo --type compactar --yes
```

- Tipos: `aereo`, `maritimo`, `compactar`, `verification`, `quotation`, `hold`.
- `--dry-run` indica cuáles faltan sin crear nada.
- `verification`, `quotation` y `hold` exigen `--accept-storage-fee`; no lo
  aceptes sin autorización explícita del usuario al cargo.
- Sin `--yes`, pide confirmación interactiva; en ejecuciones de agente usa
  `--yes` solo cuando el usuario ya pidió crear esas alertas.
- El CLI evita duplicados y confirma la creación consultando el sitio.

### Eliminar alertas

```bash
ow-cli delete-alert <TRACKING> --type aereo --dry-run
ow-cli delete-alert --id <PREFIJO_O_ID> --dry-run
ow-cli delete-alert --id <PREFIJO_O_ID> --yes
```

- `--id` acepta el UUID completo o un prefijo único; no lo mezcles con tracking
  ni `--type`.
- Si hay varias alertas del mismo tipo, el error muestra los IDs cortos.
- Usa `--dry-run` primero; confirma antes de eliminar salvo que el usuario haya
  pedido explícitamente la eliminación con `--yes`.
- Algunas alertas antiguas (`Atendida`) no son editables y el CLI lo informa.
- La confirmación verifica que desaparezca el ID seleccionado.

## Reglas para agentes

- No inventes estados, montos ni eventos: informa solo lo que devuelva el CLI.
- Para cambios, compara con `--changes` o con respuestas previas; si no hay
  referencia, indícalo.
- Las operaciones de lectura reintentan una vez ante errores de red o 5xx. Las
  creaciones y eliminaciones de alertas no se reintentan; ante un fallo incierto
  consulta `ow-cli alerts` antes de reintentar.
- Los errores se escriben en stderr y el comando termina con código 1.
- No uses alertas reales como prueba; para desarrollo usa las pruebas unitarias
  del repositorio.
