# UBICABLE: Sistema de Posicionamiento Indoor (IPS)

Este proyecto implementa un Sistema de Posicionamiento Indoor (IPS) de alta precisión, centrado en la **fusión de sensores** (BLE/WiFi y PDR) utilizando un **Filtro de Kalman Extendido con Retroalimentación Adaptativa (AFEKF)**. El sistema utiliza **XGBoost** para el posicionamiento absoluto (Fingerprinting) y garantiza una precisión sub-métrica mediante robustez algorítmica.

## Arquitectura del Proyecto

El proyecto está organizado en tres componentes principales:

1.  **`indoor_positioning_backend/` (Servidor Flask)**: El núcleo algorítmico y de datos.
      * Gestiona la base de datos **PostgreSQL/PostGIS** (Radiomap).
      * Aloja y entrena el modelo **XGBoost** para el Fingerprinting.
      * Ejecuta la lógica de **Fusión AFEKF** con detección robusta de *outliers*.
2.  **`Indoor-Positioning-App/` (Frontend React Native - Expo)**: La aplicación móvil.
      * Recolección de datos en tiempo real (BLE, WiFi, IMU/PDR).
      * Implementa el Filtro de Kalman Simple (KFS) para suavizar el RSSI.
      * Visualiza la posición fusionada en un mapa SVG.
3.  **`analysis/` (Datos y Metodología)**: Contiene los conjuntos de datos sin procesar y submuestreados.
      * `base_dataset.csv`: Datos crudos de alta densidad y estabilidad temporal.
      * `subsample_datasets/`: Conjuntos utilizados para el análisis comparativo de densidad espacial.


## Guía de Instalación y Ejecución

### Requisitos Previos

  * **Python 3.8+** (con entorno virtual activado).
  * **Node.js v24 / npm** (para React Native).
  * **PostgreSQL** (con extensión PostGIS habilitada).

### 1\. Backend (Servidor Flask)

1.  **Instalar Dependencias:**
    ```bash
    cd indoor_positioning_backend
    pip install -r requirements.txt
    ```
2.  **Configurar DB y Archivos:**
      * Asegúrate de que la base de datos PostgreSQL esté creada.
      * Crea el archivo `.env` para configurar la conexión (`DATABASE_URL`).
      * Coloca tu archivo de datos crudos (`raw_positioning_data.csv`) en la carpeta `data/`.
3.  **Ejecutar Servidor (Carga de Datos y Entrenamiento):**
    ```bash
    python run.py
    ```
    *(Este comando automáticamente crea las tablas, carga el Radiomap y entrena el modelo XGBoost).*

### 2\. Frontend (React Native)

1.  **Instalar Dependencias JS:**
    ```bash
    cd Indoor-Positioning-App
    npm install
    ```
2.  **Ejecutar y Depurar en el Móvil:**
      * Asegúrate de que el servidor Flask (`localhost:5000`) esté activo.
      * Usa **Expo Go** en tu dispositivo móvil (necesario para BLE real).
    <!-- end list -->
    ```bash
    npx expo start
    ```

-----

## Rutas Clave de la API

| Ruta | Método | Descripción |
| :--- | :--- | :--- |
| `/api/fusion_position` | `POST` | Punto de entrada principal. Recibe PDR y RSSI, devuelve la posición fusionada (X, Y) y la precisión dinámica. |
| `/api/results/kriging` | `GET` | Devuelve el mapa de calor de cobertura interpolado (Kriging) como imagen PNG. |
| `/api/results/preprocess-count` | `GET` | Muestra el conteo de RPs y la estimación de lecturas por escenario de calibración. |
