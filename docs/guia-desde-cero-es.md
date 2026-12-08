# Logistics Data Platform desde cero

Este proyecto simula cómo una empresa de logística prepara sus datos para responder preguntas como «¿qué porcentaje de entregas llegó tarde?». Trabaja con pedidos y envíos inventados. Todo lo que necesitas para ver el resultado principal se ejecuta en tu ordenador con Docker Desktop.

## El recorrido de un pedido

1. **Python genera las entradas.** Un archivo CSV contiene los pedidos y sus fechas prometidas. Un archivo JSON contiene los envíos y sus fechas reales, cuando se conocen. Los dos archivos usan el mismo identificador para relacionar cada pedido con su envío.
2. **La ETL prepara los datos.** ETL significa extraer, transformar y cargar. Aquí Python lee los archivos, pandas revisa y limpia los datos, y PostgreSQL guarda los registros válidos y los rechazos. Cada rechazo conserva el motivo y los valores originales.
3. **SQL responde las preguntas.** Las consultas relacionan pedidos y envíos y calculan el volumen por almacén, el porcentaje de entregas tardías, el tiempo medio de entrega y las incidencias por transportista.

Un ejemplo real de la demostración es `ORD-0003`. El pedido es válido y se guarda en PostgreSQL. El envío figura como entregado, pero viene sin fecha real. La ETL guarda ese envío en la tabla de rechazos, de modo que queda constancia de lo ocurrido y el resto del lote se puede procesar.

## Cómo reproducir la demostración en Windows

Abre Docker Desktop y espera a que arranque. Abre PowerShell en la carpeta **Data Engineer**, donde está `compose.yaml`. Docker Compose arranca los servicios descritos en ese archivo y permite que Python se ejecute en un contenedor.

```powershell
docker compose up -d --wait db
docker compose build etl
docker compose run --rm etl python -m logistics.generate
docker compose run --rm etl
```

Los dos primeros comandos preparan PostgreSQL y el entorno de Python. El tercero crea `data/orders.csv` y `data/shipments.json`. El último procesa los archivos. Con los datos de demostración, el resultado es **1.000 pedidos, 999 envíos y 5 registros rechazados**.

El informe completo se puede ver desde la misma ventana.

```powershell
Get-Content sql/analytics.sql | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U logistics -d logistics
```

En la tabla de puntualidad, **BCN tiene 107 retrasos de 244 entregas, un 43,85 %**. El denominador cuenta los envíos que ya llegaron. La fecha real permite saber si cada uno llegó tarde. Si se vuelve a ejecutar la carga con los mismos archivos, las tablas contienen las mismas filas. A esa propiedad se le llama **idempotencia**.

## Qué añade cada fase

| Fase | En palabras sencillas | Detalle |
| --- | --- | --- |
| v0.1 · ETL local | Genera, limpia y carga los datos. SQL devuelve los resultados. | [Código y resultados de la ETL](v0.1-es.md) |
| v0.2 · Airflow | Ejecuta los pasos en el orden correcto y muestra su estado y sus mensajes. El conjunto de pasos se llama **DAG**. | [Arranque, acceso e historial](v0.2-es.md#acceso-a-airflow-en-windows) |
| v0.3 · PySpark y Parquet | Guarda los datos válidos en Parquet, un formato que organiza los datos por columnas. Spark lee esos archivos y calcula la puntualidad. | [Exportación y comparación con SQL](v0.3-es.md) |
| v0.4 · Almacenamiento de archivos | Sube los Parquet a Azurite, que simula Azure Blob Storage en local. El manifiesto enumera los archivos y permite verificar su contenido. | [Publicación y descarga verificadas](v0.4-es.md) |
| v0.5 · Integración continua (CI) | Prepara comprobaciones automáticas para cuando haya cambios en GitHub. Los pasos se verificaron en Docker y queda pendiente su primera ejecución en GitHub. | [Workflow y resultado local](v0.5-es.md) |
| v0.6 · Dashboard | Muestra los resultados de SQL en una página local con gráficos y tablas. | [Apertura y lectura del dashboard](v0.6-es.md) |

Para ver los gráficos, el dashboard se puede abrir después de la carga con `docker compose up --build -d dashboard`. La dirección es [127.0.0.1:8501](http://127.0.0.1:8501). Airflow, Spark y Azurite se pueden ejecutar por separado. El despliegue en una cuenta real de Azure sigue pendiente.

La [guía de publicación](publicacion-es.md) explica qué se comparte en GitHub y cómo comprobar la primera ejecución automática.

## Dónde está cada cosa

- [`compose.yaml`](../compose.yaml) configura los servicios de Docker.
- [`logistics/generate.py`](../logistics/generate.py) crea los datos de demostración. [`logistics/etl.py`](../logistics/etl.py) los valida y los carga.
- [`sql/schema.sql`](../sql/schema.sql) define las tablas. [`sql/analytics.sql`](../sql/analytics.sql) contiene las consultas de negocio.
- [`tests/test_etl.py`](../tests/test_etl.py) comprueba casos como la repetición de la carga y la recuperación ante un fallo.
