# Cumplimiento del enunciado — API de predicción

Una fila por inciso del Proyecto #3 que le toca a este repositorio. Se actualiza **en el
mismo commit** que implementa cada cosa, para que la revisión final sea leer esta tabla y no
releer el PDF.

Última revisión: 2026-12-08.

## 1 · API de predicción

| Inciso | Qué pide | Dónde se cumple | Estado |
|---|---|---|---|
| 1.a | Repo independiente en GitHub con `.gitignore` | este repositorio; `.gitignore` excluye entorno, logs, caché y `.env` | **hecho** en local; falta publicar el remoto |
| 1.b | Entorno y `requirements.txt` con versiones fijas que coincidan con el entrenamiento | `requirements.txt`: scikit-learn 1.9.1, pandas 3.1.1, numpy 2.4.6, joblib 1.6.0 | **hecho** |
| 1.c | FastAPI + Uvicorn + Pydantic; pipeline cargado **una sola vez**; Swagger en `/docs` | `app/main.py:ciclo_de_vida` carga en el arranque (0.8 s) | **hecho** |
| 1.d | Los tres endpoints | `app/rutas/salud.py` y `app/rutas/predicciones.py` | **hecho** |
| 1.e | JSON plano con los nombres del pipeline; adicionales ignoradas; tabla en el README | `app/columnas.py` y `app/esquemas.py`; tabla en el README | **hecho** |
| 1.f | 200 con `uuid`, predicción y `timestamp` `YYYY-MM-DD HH:MM:SS` | `RespuestaPrediccion` | **hecho** |
| 1.g | Arreglo pelado de 1 a 1 000; un resultado por par en el mismo orden; `error` por fila; una fila mala no detiene el lote; `timestamp` único; 422 si no es arreglo, vacío o pasa de 1 000 | `predecir_varias_filas`; validación fila a fila | **hecho** |
| 1.h | 422 si falta columna o una numérica trae texto, con `detail`; 500 si el valor no es finito | 422 nativo de FastAPI; `math.isfinite` | **hecho** |
| 1.i | `logs/api.log` con cada solicitud y su `uuid`, y las advertencias; no rechaza valores raros; no valida coherencia entre columnas | `app/observabilidad.py` y `Motor.advertencias` | **hecho** |
| 1.j | README con cómo levantarlo, ejemplo de `curl` y cómo obtener el modelo | `README.md` | **hecho** |

## 3 · Convenciones

| Inciso | Qué pide | Dónde se cumple | Estado |
|---|---|---|---|
| 3.a | Código, comentarios y commits en español | todo el repositorio | **hecho** |
| 3.b | PEP 8 a 79 caracteres, tipos y docstrings estilo Google | `pyproject.toml`: `line-length = 79` desde el primer commit | **hecho** |
| 3.c | Dependencias con versión fija; commits pequeños con título corto y viñetas | `requirements.txt` | **hecho** |

---

## Desviaciones, y por qué

Tres cosas no salen exactamente como el enunciado las dibuja. Las tres están razonadas y
documentadas en el README; ninguna es un atajo.

**1. El contrato son tres columnas, no las ocho del ejemplo (inciso 1.e).** El pipeline de
este proyecto recibe `shop_id` e `item_id` y deriva por dentro la categoría, el calendario,
los rezagos y las medias móviles. El propio enunciado lo anticipa: *"las columnas reales
dependen del pipeline de cada grupo"*. Verificado ejecutando el artefacto.

**2. `shop_id` e `item_id` no admiten nulo**, aunque el inciso 1.e diga que las obligatorias
pueden venir en `null` *porque el pipeline imputa los nulos*. Aquí no son características
imputables: son las claves con las que el pipeline cruza sus catálogos y su historial. Un
nulo no produciría una imputación, sino una predicción sin sentido. `date_block_num`, que sí
tiene un valor por defecto razonable, es opcional y admite nulo.

**3. La predicción se acota a [0, 20].** Kaggle recorta el objetivo real a ese rango y el
Proyecto #2 entrenó contra el objetivo recortado. El recorte se registra como advertencia
cuando el desvío supera media unidad, que es lo que pide el inciso 1.i: advertir y responder
igual. Sin esa tolerancia, el ruido de coma flotante alrededor de cero generaba dos mil
líneas de log por cada lote de mil pares.

---

## Verificado contra uvicorn, no solo con TestClient

Lo comprobado el 2026-12-08 con el servidor levantado de verdad:

| Caso | Resultado |
|---|---|
| `/health` con el modelo cargado | 200, `modelo_cargado: true` |
| `/predict_one_row` con un par real | 200, 0.4607 unidades |
| Falta una columna obligatoria | 422 con `detail` |
| Columna numérica con texto | 422 con `detail` |
| Lote de 3 | 200, tres resultados en orden y un solo `timestamp` |
| Lote con una fila sin `item_id` | 200; esa fila nula con su motivo, las otras dos predichas |
| Cuerpo que no es un arreglo | 422 |
| Lote vacío | 422 |
| Lote de 1 001 | 422 nombrando el máximo |
| `item_id` inexistente | 200, con la advertencia en el log |
| Lote de 1 000 | 200 en ~1.0 s |
