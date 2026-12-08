# Publicación del portfolio en GitHub

La versión local v0.6 reúne la ETL, PostgreSQL, Airflow, la exportación a Parquet con PySpark, Azurite, el workflow de pruebas y el dashboard. El nombre propuesto del repositorio es `logistics-data-platform`.

## Qué se comparte

En GitHub se comparte el código, el README en inglés, las guías en español, los archivos de Docker, las consultas SQL, las pruebas y el workflow de GitHub Actions. Cualquiera que descargue el proyecto puede generar los mismos datos sintéticos.

Los archivos de `data/`, incluidas las exportaciones Parquet, se generan en cada instalación y están excluidos por `.gitignore`. También se excluyen los entornos locales de Python y los archivos `.env`. Las conexiones de Docker Compose usan el entorno de demostración local. La clave pública de Azurite identifica su cuenta de pruebas.

## Del repositorio local a GitHub

El primer commit representa el estado actual del proyecto. Su fecha y autor proceden de Git al crearlo. El historial posterior reflejará los cambios que se hagan desde ese punto.

Un repositorio público permite que quien reciba el CV abra el enlace. En un repositorio privado, cada persona que quiera verlo necesita acceso. La publicación consiste en crear el repositorio en la cuenta elegida y subir la rama `main`.

## Qué confirma la primera ejecución remota

En la pestaña **Actions** de GitHub, el flujo se llama **ETL checks**. La primera ejecución debe compilar la imagen, arrancar PostgreSQL, pasar las cuatro pruebas de la ETL, obtener 1.000 pedidos, 999 envíos y 5 rechazos, y ejecutar las consultas SQL. Estos pasos se verificaron localmente en Docker. El estado en GitHub se conoce cuando termina esa primera ejecución remota.

La descripción del portfolio puede indicar que Airflow, Spark y el dashboard se demostraron en Docker y que la integración de Blob Storage se verificó con Azurite.
