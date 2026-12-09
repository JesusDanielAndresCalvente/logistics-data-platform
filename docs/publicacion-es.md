# Publicación del portfolio en GitHub

La v0.6 reúne la ETL, PostgreSQL, Airflow, la exportación a Parquet con PySpark, Azurite, el workflow de pruebas y el dashboard. El proyecto está publicado en el [repositorio logistics-data-platform](https://github.com/JesusDanielAndresCalvente/logistics-data-platform).

## Qué se comparte

En GitHub se comparte el código, el README en inglés, las guías en español, los archivos de Docker, las consultas SQL, las pruebas y el workflow de GitHub Actions. Cualquiera que descargue el proyecto puede generar los mismos datos sintéticos.

Los archivos de `data/`, incluidas las exportaciones Parquet, se generan en cada instalación y están excluidos por `.gitignore`. También se excluyen los entornos locales de Python y los archivos `.env`. Las conexiones de Docker Compose usan el entorno de demostración local. La clave pública de Azurite identifica su cuenta de pruebas.

## Del repositorio local a GitHub

El primer commit contiene la versión inicial que se publicó. Los commits siguientes registran los cambios posteriores, como las mejoras en la documentación y los comentarios del código.

El enlace del CV abre la rama pública `main`, donde están el README, el código y las instrucciones de ejecución.

## Qué confirma la primera ejecución remota

La primera ejecución de **ETL checks** terminó correctamente en GitHub Actions. Construyó la imagen, arrancó PostgreSQL y pasó las cuatro pruebas de la ETL. La carga produjo **1.000 pedidos, 999 envíos y 5 rechazos**, y las consultas SQL se ejecutaron sin errores. [Ver la primera ejecución](https://github.com/JesusDanielAndresCalvente/logistics-data-platform/actions/runs/48043661126)

Airflow, PySpark y el dashboard se verificaron por separado en Docker. La subida y descarga de Parquet mediante el SDK de Azure Blob Storage se comprobaron en local con Azurite.
