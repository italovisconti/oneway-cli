# Instrucciones para agentes

- Lee `.opencode/skills/oneway-cli/SKILL.md` antes de usar el CLI; contiene
  comandos, flags, formatos JSON y reglas de confirmación.
- Las credenciales se proporcionan mediante `ONEWAY_EMAIL` y `ONEWAY_PASSWORD`.
  Nunca escribas sus valores en archivos versionados, mensajes o registros.
- El archivo local `.env` está ignorado por Git y contiene credenciales en
  texto plano. El CLI no lo carga automáticamente: antes de ejecutarlo carga sus
  variables en el entorno sin mostrar su contenido, por ejemplo con
  `set -a; source .env; set +a`. No imprimas ni muestres su contenido.
- En el repositorio usa `.venv/bin/ow-cli`; si está instalado globalmente, usa
  `ow-cli`. Comprueba la sesión con `session-status` si es necesario.
- Prefiere `--json` cuando necesites interpretar datos; no inventes estados ni
  resultados que el CLI no haya devuelto.
- El usuario puede pedir consultas de órdenes, seguimiento y alertas en lenguaje
  natural: `orders`, `summary`, `track`, `alerts` y `track --changes` son de
  solo lectura (salvo actualizar la caché local de sesión o el snapshot de
  `--changes`).
- Si el usuario solicita explícitamente crear o eliminar una alerta concreta,
  esa solicitud autoriza esa operación. Usa `--dry-run` primero cuando ayude a
  confirmar el objetivo; no elimines alertas ajenas al pedido y no aceptes
  cargos de almacenamiento sin autorización explícita del usuario.
- No crees ni elimines alertas reales durante pruebas automáticas o de
  desarrollo; usa mocks y pruebas unitarias.
- Para informar cambios de estado, usa `track <TRACKING> --changes` o compara
  con datos previos disponibles; si no hay referencia, informa el estado actual
  sin afirmar que haya cambiado.
- Tras crear una alerta, si hay un fallo de red incierto, ejecuta
  `alerts <TRACKING>` antes de reintentar: las mutaciones no se reintentan solas.
- Ejecuta las pruebas con `uv run python -m unittest discover -s tests` o
  `.venv/bin/python -m unittest discover -s tests`.
