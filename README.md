# predict_future_sales_api

Servicio HTTP que predice las **ventas mensuales** (`item_cnt_month`) de un par
tienda-producto, con el modelo entrenado en
[predict_future_sales](https://github.com/dannygarcia-hue/predict_future_sales)
(competencia *Predict Future Sales*, de 1C Company).

Es la segunda de las tres piezas del Proyecto #3: investigación → **API** → web app.

**Estado:** funcional y verificado contra uvicorn, no solo con `TestClient`. 26 pruebas,
`ruff` limpio. El par `shop_id=5`, `item_id=5037` del `test.csv` de la competencia devuelve
**0.4607 unidades** para noviembre de 2015.

---

## Puesta en marcha

```bash
conda create -n env_predict_future_sales_api python=3.11 -y
conda activate env_predict_future_sales_api
pip install -r requirements.txt
uvicorn app.main:app --reload          # http://127.0.0.1:8000
```

La documentación interactiva queda en <http://127.0.0.1:8000/docs> y el esquema en
<http://127.0.0.1:8000/openapi.json>.

O con los atajos: `make instalar`, `make servir`, `make verificar`, `make ayuda`.

> **Ejecutar siempre con el entorno activado.** Invocar directamente el `python.exe` del
> entorno mata el proceso sin excepción de Python en cuanto scikit-learn toca BLAS: las DLL
> de MKL no entran al PATH de búsqueda. Desde terminal, la forma segura es
> `conda run -n env_predict_future_sales_api --no-capture-output <comando>`.

### El archivo del modelo

**Viaja dentro del repositorio**, en `modelos/pipeline_completo.pkl` (8.5 MB). No hay ningún
paso manual: un clon y un `pip install` bastan para predecir.

Lo que sí hace falta es el paquete que define los operadores del pipeline, porque `joblib`
guarda las clases **por referencia** y no su código. Está en `requirements.txt` y se instala
solo desde su repositorio público:

```
predict_future_sales @ git+https://github.com/dannygarcia-hue/predict_future_sales.git
```

Las versiones de `scikit-learn`, `pandas`, `numpy` y `joblib` están fijadas a las del
entrenamiento. Un desajuste ahí falla al deserializar o, peor, cambia el resultado.

---

## Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Indica si el servicio está activo y si el modelo quedó cargado. **503** si no. |
| POST | `/predict_one_row` | Predice **un** par tienda-producto. |
| POST | `/predict_multiple_rows` | Predice **de 1 a 1 000** pares en un arreglo JSON. |
| GET | `/docs` · `/openapi.json` | Documentación y esquema. |

---

## Columnas de entrada

| Columna | Tipo | Obligatoria | Qué es | Valores válidos |
|---|---|---|---|---|
| `shop_id` | entero | sí | Identificador de la tienda. | 0 a 59 en el entrenamiento; 42 de ellas aparecen en test. |
| `item_id` | entero | sí | Identificador del producto. | 0 a 22169 en el catálogo; 21807 con ventas registradas. |
| `date_block_num` | entero o nulo | no | Mes consecutivo a predecir. 0 es enero de 2013, así que 34 es noviembre de 2015, el mes de la competencia. | 0 a 34. Si falta o viene nulo, se asume 34. |

**Son tres columnas, no las ocho del ejemplo del enunciado.** No es una simplificación: el
pipeline de este proyecto recibe las dos claves y deriva por dentro la categoría del
producto, la ciudad de la tienda, el calendario, los rezagos de los meses anteriores y las
medias móviles, a partir de tablas que guardó al entrenarse. El enunciado ya lo anticipa:
*"las columnas reales dependen del pipeline de cada grupo"*.

**Las columnas adicionales se ignoran.** Enviar `item_price` o `lag_1` no es un error: el
servicio los descarta, igual que haría el pipeline.

**`shop_id` e `item_id` no admiten nulo.** No son características imputables, sino las claves
con las que el pipeline cruza sus catálogos y su historial: sin ellas no hay nada que
predecir. `date_block_num` sí es opcional.

---

## Ejemplos

### Una fila

```bash
curl -s -X POST http://127.0.0.1:8000/predict_one_row \
  -H "Content-Type: application/json" \
  -d '{"shop_id": 5, "item_id": 5037, "date_block_num": 34}'
```

```json
{
  "uuid": "a89f33ba-fe77-46aa-9493-1813216dd5cd",
  "item_cnt_month": 0.4607,
  "timestamp": "2026-12-08 18:27:19"
}
```

### Un lote

El cuerpo es un **arreglo JSON sin llave contenedora**, de 1 a 1 000 pares.

```bash
curl -s -X POST http://127.0.0.1:8000/predict_multiple_rows \
  -H "Content-Type: application/json" \
  --data-binary @ejemplos/lote_3_pares.json
```

```json
[
  {"uuid": "1f18...", "item_cnt_month": 0.4607, "timestamp": "2026-12-08 18:29:25", "error": null},
  {"uuid": "1f18...", "item_cnt_month": 0.0,    "timestamp": "2026-12-08 18:29:25", "error": null},
  {"uuid": "1f18...", "item_cnt_month": 0.7365, "timestamp": "2026-12-08 18:29:25", "error": null}
]
```

Hay **un resultado por fila enviada y en el mismo orden**, así que se pueden emparejar por
posición. El `timestamp` es el mismo para todo el lote, y el `uuid` también: identifica la
solicitud, que es lo que queda registrado en `logs/api.log`.

**Una fila inválida no detiene el lote.** Vuelve con `item_cnt_month` nulo y el motivo en
`error`, y las demás se predicen igual:

```bash
curl -s -X POST http://127.0.0.1:8000/predict_multiple_rows \
  -H "Content-Type: application/json" \
  --data-binary @ejemplos/lote_con_error.json
```

```json
[
  {"uuid": "...", "item_cnt_month": 0.4607, "timestamp": "...", "error": null},
  {"uuid": "...", "item_cnt_month": null,   "timestamp": "...", "error": "item_id: Field required"},
  {"uuid": "...", "item_cnt_month": 0.7365, "timestamp": "...", "error": null}
]
```

Abortar un lote de 1 000 por una fila rara descarta 999 predicciones buenas. Por eso un
**200 significa que el lote se procesó, no que todas las filas salieran bien**.

### Cuerpos de ejemplo

En [`ejemplos/`](ejemplos/), con pares reales del `test.csv` de la competencia:

| Archivo | Endpoint | Respuesta |
|---|---|---|
| `una_fila.json` | `/predict_one_row` | 200 · 0.4607 unidades |
| `lote_3_pares.json` | `/predict_multiple_rows` | 200 · tres predicciones |
| `lote_con_error.json` | `/predict_multiple_rows` | 200 · a la fila 1 le falta `item_id` |

---

## Errores

| HTTP | Cuándo |
|---|---|
| 422 | Falta una columna obligatoria, o una columna numérica trae texto. El cuerpo trae `detail` con la causa. |
| 422 | El cuerpo del lote no es un arreglo, está vacío, o trae más de `MAXIMO_DE_FILAS` pares. |
| 500 | El modelo generó un valor no numérico o infinito. El servicio se niega a devolver un número roto. |
| 503 | El modelo no está cargado. El proceso vive, pero no puede predecir. |

---

## Qué queda registrado

Cada solicitud se escribe en **`logs/api.log`** con su `uuid`, y además por la salida
estándar, porque un proceso en contenedor se lee desde ahí. Las advertencias del inciso 1.i:

- `shop_id` o `item_id` que el modelo nunca vio.
- Filas que no traen `date_block_num` y a las que se asume el mes por defecto.
- Predicciones que se salen del rango esperado.

**El servicio no rechaza valores raros: advierte y responde igual.** No es laxitud: el 48 %
de los pares que hay que predecir no tiene historial, así que un producto desconocido es el
caso normal, no un error del cliente.

```
2026-12-08 18:30:55 | INFO     | e4d5343f | /predict_one_row | shop=5 item=999999 | item_cnt_month=0.0000
2026-12-08 18:30:55 | WARNING  | e4d5343f | item_id 999999 no visto en el ajuste
```

Las advertencias de rango llevan una **tolerancia** (`TOLERANCIA_RANGO`, media unidad). El
modelo devuelve valores minúsculos a ambos lados del cero para los pares sin historial, y
registrar un `-0.0016` como anomalía llenaría el archivo de ruido: un lote de 1 000 pares
producía dos mil líneas de advertencia y escondía las que de verdad importan.

---

## Configuración

Todo por variables de entorno, ninguna obligatoria. La lista comentada está en
[`.env.ejemplo`](.env.ejemplo).

| Variable | Por defecto | Para qué |
|---|---|---|
| `RUTA_MODELO` | `modelos/pipeline_completo.pkl` | Ruta del pipeline. |
| `MAXIMO_DE_FILAS` | `1000` | Tope de pares por petición en el lote. |
| `CARPETA_LOGS` | `logs` | Dónde se escribe `api.log`. |
| `NIVEL_LOG` | `INFO` | Nivel de registro. |
| `MES_POR_DEFECTO` | `34` | Mes que se asume cuando no se envía. |
| `MINIMO_PLAUSIBLE` · `MAXIMO_PLAUSIBLE` | `0` · `20` | Rango al que se acota la predicción. |
| `TOLERANCIA_RANGO` | `0.5` | Desvío a partir del cual el recorte se registra. |

### Por qué se acota a [0, 20]

Kaggle recorta el objetivo real a ese rango y el Proyecto #2 entrenó contra el objetivo ya
recortado. Devolver unidades negativas sería incoherente con el modelo que las produjo, y un
número negativo de unidades vendidas no significa nada para quien lo lea.

---

## Estructura

```
predict_future_sales_api/
├── app/
│   ├── main.py              Fábrica de la aplicación y carga del modelo al arrancar
│   ├── configuracion.py     Variables de entorno -> dataclass inmutable, memorizada
│   ├── columnas.py          Las 3 columnas de entrada, con tipo y descripción
│   ├── esquemas.py          Modelos Pydantic de entrada y salida
│   ├── modelo.py            Carga del .pkl, predicción y advertencias
│   ├── observabilidad.py    Registro a logs/api.log y a la salida estándar
│   └── rutas/
│       ├── salud.py         /health
│       └── predicciones.py  /predict_one_row y /predict_multiple_rows
├── modelos/                 El pipeline completo (8.5 MB), versionado
├── ejemplos/                Tres cuerpos JSON listos para curl o Postman
├── tests/                   26 pruebas
├── logs/                    api.log, no versionado
├── CUMPLIMIENTO.md          Qué inciso del enunciado cumple cada parte
└── Makefile                 instalar · servir · probar · lint · verificar
```

---

## Pruebas

```bash
make verificar     # ruff + pytest
```

Las pruebas cargan el modelo **de verdad**: viaja en el repositorio, así que no hay nada que
simular ni que saltarse.

**Pero las pruebas no bastan.** `TestClient` llama a la aplicación en proceso: no arranca
uvicorn ni genera el OpenAPI que verá quien consuma el servicio. Antes de dar algo por
terminado hay que levantarlo y mandarle una petición real, y también un error:

```bash
make servir
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/predict_one_row \
  -H "Content-Type: application/json" --data-binary @ejemplos/una_fila.json
curl -s -X POST http://127.0.0.1:8000/predict_one_row \
  -H "Content-Type: application/json" -d '{"shop_id": 5}'
```

---

## Rendimiento

Medido en esta máquina, con el modelo ya caliente:

| Operación | Tiempo |
|---|---|
| Cargar el `.pkl` al arrancar | 0.8 s |
| Predecir una fila | menos de 0.1 s |
| Predecir un lote de 1 000 | **~1.0 s de extremo a extremo** |

El modelo se carga **una sola vez, al arrancar**. Hacerlo en cada petición sería el grueso
del tiempo de respuesta.

---

## Problemas conocidos

**`/health` devuelve 503.** El `.pkl` no se pudo cargar. El cuerpo trae la causa en
`detalle`. Lo más común es que falte el paquete `predict_future_sales`: sin él, `joblib` no
encuentra las clases de los operadores. Se instala con `pip install -r requirements.txt`.

**El proceso muere sin excepción de Python.** Es el PATH de DLL de BLAS: se invocó el
`python.exe` del entorno sin activarlo. Usar `conda run -n env_predict_future_sales_api
--no-capture-output`.

**`make: command not found`.** Windows no trae `make`. Se instala con
`conda install -c conda-forge make`, o se invoca a mano lo que envuelve cada objetivo.
