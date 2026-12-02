# Agente de triaje de incidentes

[English](README.md) · [Español](README.es.md)

MVP en Python 3.11+ para investigar incidentes de procesamiento de pedidos, proponer un parche acotado y verificarlo mediante pytest independiente. Compara un agente iterativo con herramientas frente a una **referencia de un solo intento**, con el mismo modelo configurable y presupuesto total de tokens.

Utiliza OpenAI SDK oficial, Pydantic y pytest, sin framework de agentes. La suite y el benchmark programado funcionan offline, sin API key.

## Arquitectura

```text
Incidente
  Agente: inspeccionar → proponer → editar archivo permitido → probar → repetir
  Baseline: contexto suministrado → una respuesta estructurada → aplicar
              ↓
  Auditoría JSON + SHA-256 antes/después
              ↓
  Evaluador externo: copia limpia → pruebas públicas → pruebas ocultas
              ↓
  Evidencia por ejecución + resumen cuantitativo
```

| Componente | Responsabilidad |
| --- | --- |
| `src/agent/core.py` | Orquestación explícita, validación, iteraciones, presupuesto y verificación pública final |
| `src/agent/baseline.py` | Una llamada estructurada, sin herramientas, reintentos ni feedback |
| `src/agent/provider.py` | Adaptador OpenAI y reserva conservadora de presupuesto |
| `src/tools/` | Inspección relativa al workspace, lista exacta de escritura y subprocess pytest fijo |
| `src/telemetry/audit_logger.py` | JSON validado por Pydantic, claves ordenadas y reemplazo atómico |
| `benchmark/` | Fixtures de falla única, proveedor offline y evaluación independiente |
| `tests/` | Agente, proveedor, límites de archivos, evaluación, baseline y CLI offline |

Herramientas: `list_files`, `read_file`, `search_code`, `write_file`, `run_tests`. **Solo puede editarse `orders.py`**. El agente no decide su propio éxito: al terminar normalmente se ejecutan las pruebas públicas y luego el evaluador externo determina el resultado completo.

## Inicio rápido offline

Desde la raíz; Python 3.11+ (CI incluye 3.11, 3.12 y 3.13):

```sh
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell, en su lugar:
# .venv/Scripts/Activate.ps1
python -m pip install -r requirements.lock.txt
python -m pip install --no-deps -e .
python -m pip check
python -m pytest -q -ra
python -m benchmark.evaluate --offline
```

El lock fija las dependencias verificadas. `benchmark/` es un evaluador del repositorio; ejecutarlo desde la raíz, no como paquete instalado independiente.

Cinco incidentes por dos modos generan diez ejecuciones independientes. Los reportes quedan en `logs/benchmarks/` y las auditorías en `logs/runs/`; Git ignora esos artefactos.

```sh
python -m benchmark.evaluate --offline --incident 01_item_quantities.json --mode baseline
python -m benchmark.evaluate --offline --runs 2 --mode agent
python benchmark/evaluate.py --offline
python benchmark/demo.py
```

`benchmark/demo.py` es la demo offline. `triage` ejecuta un incidente **con modelo real** y no admite una opción offline.

## Límites y evaluación

- Rutas relativas al workspace; se rechazan rutas absolutas, escapes, archivos de evaluación, symlinks/reparse points y hardlinks.
- Lectura restringida por extensión/tamaño; escritura solo de `orders.py`, hasta 32 KB UTF-8.
- Pydantic rechaza campos desconocidos y valida argumentos/resultados.
- pytest se ejecuta sin shell ni argumentos elegidos por el modelo, sin credenciales API en su entorno, con plugins automáticos desactivados y timeout.
- Cada ejecución recibe una copia nueva con un defecto determinístico; los workspaces temporales se eliminan al salir.

**Es una frontera de acceso a archivos para fixtures locales confiables, no aislamiento de sistema operativo.** Python ejecutado puede acceder a recursos del equipo o a la red. El timeout no garantiza terminar todos los descendientes. Código no confiable requiere contenedor/VM y controles de recursos/red. Se asume que no hay modificaciones hostiles concurrentes.

| Incidente | Defecto | Pruebas ocultas |
| --- | --- | --- |
| `01_item_quantities.json` | Subtotal ignora cantidades | Otras cantidades y validación |
| `02_shipping_threshold.json` | Límite incorrecto de envío gratis | Umbral exacto y valores vecinos |
| `03_refund_history.json` | Ignora reintegros previos | Reintegros sucesivos y saldo |
| `04_discount_rounding.json` | Redondea por unidad | Descuentos decimales y combinaciones |
| `05_invalid_state_transition.json` | Omite controles de estado | Transiciones inválidas/repetidas |

Importes en centavos enteros. Envío gratuito desde **5000 centavos inclusive**. Descuentos Decimal finitos entre 0 y 100 sobre el subtotal agregado, redondeados una vez con `ROUND_HALF_UP`. Cancelación: `PAID → CANCELLED`; reintegro: `PAID/SHIPPED → REFUNDED`.

Las pruebas públicas son visibles; las ocultas están fuera del workspace del agente. Son ocultas para el agente, no confidenciales para quien lee el repositorio. El evaluador crea otra copia limpia, transfiere solo `orders.py`, restaura tests/configuración confiables y verifica ambas suites por separado. Aprobar ejemplos públicos no basta.

`status="validated"` significa validación pública. El éxito completo es `metadata.evaluation_success`, que exige `public_tests_passed` y `hidden_tests_passed`. El código de salida de la CLI por sí solo no prueba reparación: CI comprueba los resultados del reporte.

### Agente frente a baseline

El agente obtiene contexto y feedback usando herramientas. El baseline recibe la descripción, `orders.py` completo y la prueba pública objetivo; responde una sola vez con `{ "content": "..." }`. JSON o parches inválidos fallan sin reintento.

Ambos usan copias privadas, mismo modelo, presupuesto total, frontera de escritura y evaluador. El contexto inicial difiere deliberadamente. La generación se limita a 2048 tokens por turno del agente y 8192 para la respuesta completa del baseline. Es una comparación controlada de MVP, no un ranking estadístico de modelos.

## Resultados offline registrados

| Modo | Reparaciones verificadas | Llamadas programadas promedio | Tokens | Latencia promedio |
| --- | --- | --- | --- | --- |
| agent | 5/5 | 5 | 0 | 2,595 s |
| single_shot_baseline | 5/5 | 1 | 0 | 1,270 s |

Auditoría del 2026-12-01; [evidencia por incidente](docs/OFFLINE_BENCHMARK.md). **El proveedor offline es un oráculo programado que aplica la solución de referencia**. Verifica orquestación, edición, límites y evaluación; no demuestra que un LLM haya resuelto los incidentes. Ambos reciben esa solución y no se llama ninguna API. Los costos permanecen `N/A` sin tarifas configuradas.

Para comparar modelos reales, registrar resultados por incidente, repeticiones, modelo, consumo real del SDK, tarifas y latencia.

## Modo OpenAI opcional

```powershell
$env:USE_REAL_LLM = "true"
$env:LLM_PROVIDER = "openai"
$env:LLM_MODEL = "gpt-4.1-mini"
# Configurar OPENAI_API_KEY fuera de archivos versionados.
python -m benchmark.evaluate --runs 1
python -m benchmark.evaluate --incident 04_discount_rounding.json --mode all
triage benchmark/incidents/03_refund_history.json
```

En POSIX utilizar `export`. `OPENAI_API_KEY` tiene prioridad sobre la alternativa heredada `API_KEY`. Sin clave se devuelve error antes de crear el cliente. No se hicieron llamadas reales para la publicación documentada.

El modelo debe admitir herramientas y Structured Outputs. Se utiliza Chat Completions del SDK oficial sin reintentos implícitos. `.env.example` contiene la clave vacía; `.env` no se carga automáticamente.

| Variable | Uso |
| --- | --- |
| `OPENAI_API_KEY` / `API_KEY` | Credencial principal / alternativa heredada |
| `LLM_PROVIDER` | Solo `openai` en este MVP |
| `LLM_MODEL` | Identificador requerido para modo real |
| `INPUT_COST_PER_MILLION` / `OUTPUT_COST_PER_MILLION` | Tarifas USD opcionales del modelo elegido |

Opciones del benchmark: `--mode all\|agent\|baseline`, `--incident <filename.json>`, `--runs N`, `--max-iterations N`, `--token-budget N`, `--log-root <directory>`. `triage --target <trusted-repository>` admite un fixture propio confiable; sin él prepara el incidente seleccionado. La CLI conserva su workspace en `logs/workspaces/` para inspección.

## Auditoría, presupuesto y CI

Cada JSON registra incidente, modo, pasos ordenados, argumentos/resultados validados, tiempos, consumo real del SDK y costo opcional. Las escrituras incluyen SHA-256 antes/después. Claves ordenadas, secuencias estables y reemplazo atómico hacen consistente la serialización, pero IDs, fechas, respuestas y latencias varían: las ejecuciones completas no son idénticas byte a byte. No es un log firmado, append-only ni resistente a toda manipulación. No se solicita ni registra razonamiento privado del modelo. No incluir secretos ni información sensible en incidentes o archivos que puedan ingresar en prompts/auditorías.

Antes de llamar al modelo se reserva capacidad mediante estimación UTF-8 conservadora y margen de protocolo; luego se contabiliza el consumo real. Agotar iteraciones o presupuesto tiene estados explícitos. Es un control local, **no garantía de facturación**; el proveedor puede calcular sobrecarga diferente. Solo se calcula costo con tarifas configuradas.

[CI](https://github.com/HiroNk11/incident-triage-agent/actions/workflows/ci.yml) ejecuta pytest y comprueba los diez resultados offline en Python 3.11–3.13 con credenciales vacías. `.gitignore` excluye entornos, bytecode, cachés, `.env`, logs, workspaces, builds y cobertura. El resumen revisado de `docs/` es evidencia intencional. Ejecutar pytest desde la raíz con su `testpaths`; recopilar recursivamente todos los fixtures incluiría ejemplos deliberadamente defectuosos.

Esta guía cubre el uso y las limitaciones del MVP en español; los reportes técnicos e identificadores conservan sus nombres originales.

## FinOps / Costos

[Default-safe external services, offline operation and hosting limits / Proveedores externos, ejecución offline y límites de hosting](FINOPS.md).

Explicit billing opt-in / Habilitación explícita de consumo: `USE_REAL_LLM=true`. Without it, CLI and benchmark use the offline oracle; setting an API key alone is insufficient. / Sin este flag se usa el oráculo offline; una API key sola no habilita consumo.
