# Atajos del servicio. Todo va envuelto en `conda run`, que es la forma
# segura de ejecutar en esta maquina.
#
# Si `make` no esta instalado (Windows no lo trae), se puede instalar con
#   conda install -c conda-forge make
# o invocar a mano lo que envuelve cada objetivo.

ENV = env_predict_future_sales_api
RUN = conda run -n $(ENV) --no-capture-output

.PHONY: ayuda instalar servir probar lint formato verificar limpiar

ayuda:
	@echo "instalar   crea el entorno e instala requirements.txt"
	@echo "servir     levanta uvicorn en http://127.0.0.1:8000"
	@echo "probar     ejecuta pytest"
	@echo "lint       ruff format --check + ruff check"
	@echo "formato    aplica formato y correcciones automaticas"
	@echo "verificar  lint + pruebas: lo que debe pasar antes de un commit"

instalar:
	conda create -n $(ENV) python=3.11 -y
	$(RUN) pip install -r requirements.txt

servir:
	$(RUN) python -m uvicorn app.main:app --reload --port 8000

probar:
	$(RUN) python -m pytest -q

lint:
	$(RUN) ruff format --check .
	$(RUN) ruff check .

formato:
	$(RUN) ruff format .
	$(RUN) ruff check --fix .

verificar: lint probar

limpiar:
	rm -rf .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -exec rm -rf {} +
