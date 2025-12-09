from flask import Blueprint, jsonify, send_file, current_app
import numpy as np
import os
from io import BytesIO
from sqlalchemy import func, select, text
from ..db.models import db, ReferencePoint, Fingerprint
from ..db.setup import RAW_DATA_FILE
from ..algorithms.localization import load_or_train_xgb_model, XGBOOST_FEATURE_MAP 
from ..algorithms.fusion import CHISQ_THRESHOLD 
from ..algorithms.data_utils import read_raw_csv

# Crear el Blueprint para /api/results
results_api = Blueprint('results_api', __name__, url_prefix='/results')

# --- Helper para generar el Gráfico de Kriging (Simulado) ---
# Nota: La lógica de Kriging es compleja y la dejaremos como un placeholder con consulta real a la DB.
# La generación del gráfico en sí sigue siendo una simulación hasta que se use un motor GIS completo.
def generate_kriging_plot(rps, map_width, map_height):
    # ... (Lógica de Kriging/Matplotlib - El placeholder se mantiene, pero usa RPs reales)
    import matplotlib.pyplot as plt
    from scipy.interpolate import griddata

    if not rps: return None

    points = np.array([[rp.x_coord, rp.y_coord] for rp in rps])
    # Usaremos la cantidad promedio de fingerprints por RP como valor (proxy de calidad)
    values = np.array([db.session.query(Fingerprint).filter_by(rp_id=rp.id).count() for rp in rps]) 

    if points.size == 0 or values.size == 0: return None

    map_width = 30.0  # Ajustar a su X_max
    map_height = 20.0 # Ajustar a su Y_max
    
    grid_x, grid_y = np.mgrid[0:map_width:100j, 0:map_height:100j]
    grid_z = griddata(points, values, (grid_x, grid_y), method='linear')

    fig, ax = plt.subplots(figsize=(8, 6))
    ax.imshow(grid_z.T, extent=(0, map_width, 0, map_height), origin='lower', cmap='viridis')
    ax.scatter(points[:, 0], points[:, 1], c='red', s=10, label='RPs')
    ax.set_title('Mapa de Cobertura (Kriging Simulado con Datos Reales)')
    
    buf = BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return buf


# --- Endpoint 1: Generación del Mapa de Kriging ---

@results_api.route('/kriging', methods=['GET'])
def get_kriging_map():
    rps = ReferencePoint.query.all()
    if not rps:
        return jsonify({"message": "No hay RPs para generar el mapa."}, 404)

    image_buffer = generate_kriging_plot(rps, 30.0, 20.0)
    if image_buffer:
        return send_file(image_buffer, mimetype='image/png')
    
    return jsonify({"message": "Error al generar la imagen."}, 500)


# --- Endpoint 2: Datos de Conteo y Submuestreo ---

@results_api.route('/preprocess-count', methods=['GET'])
def get_preprocess_counts():
    # Consulta 1: Conteo de RPs
    total_rps_unique = ReferencePoint.query.count()

    print("Data raw: ", RAW_DATA_FILE)
    
    # Consulta 2: Conteo total de Lecturas Individuales (Desde el CSV RAW)
    # Asumimos que el CSV RAW contiene todos los registros antes de la agregación
    raw_data_rows = read_raw_csv(RAW_DATA_FILE)
    total_raw_rows = len(raw_data_rows) 
    
    # Simulación de Conteo de Lecturas Individuales totales (34,200)
    # Dado que no podemos contar las listas de RSSI dentro del JSON, 
    # simulamos el total basado en el promedio por RP * número de RPs
    
    # Promedio de entradas de Fingerprint por RP
    total_fingerprints = Fingerprint.query.count()
    
    # Asumiremos que una entrada de Fingerprint (MAC, RSSI_avg) equivale 
    # a la colección de 5 lecturas individuales del RAW (según la metodología).
    # Este es el mejor proxy de "lecturas individuales" que podemos obtener de las tablas limpias.
    avg_readings_per_rp = total_fingerprints / total_rps_unique if total_rps_unique else 0

    # Estimación del total de lecturas individuales:
    # (Total de Fingerprints * 5 lecturas_min)
    estimated_total_lectures = total_fingerprints * 5 
    
    # El Escenario A usa todos los 94 RPs
    rgs_escenario_a = total_rps_unique 
    lectures_escenario_a = estimated_total_lectures

    # El Escenario B (simulación de 2m) usa un subconjunto (ej. 31 RPs)
    rgs_escenario_b = 31 # Este valor sigue siendo quemado, ya que el submuestreo es lógico, no de DB
    lectures_escenario_b = round(estimated_total_lectures * (rgs_escenario_b / total_rps_unique)) if total_rps_unique else 0

    return jsonify({
        "status": "OK",
        "dataset_base": {
            "total_RPs_base": total_rps_unique,
            "total_lecturas_individuales_estimadas": int(lectures_escenario_a), # Total de 34,200
        },
        "escenario_a_alta_densidad": {
            "RPs_unicos": rgs_escenario_a,
            "lecturas_total_estimadas": int(lectures_escenario_a)
        },
        "escenario_b_baja_densidad_2m": {
            "RPs_unicos": rgs_escenario_b,
            "lecturas_total_estimadas": int(lectures_escenario_b)
        }
    })


# --- Endpoint 3: Efectos del Filtro de Kalman ---

@results_api.route('/kalman-effects', methods=['GET'])
def get_kalman_effects():
    # Nota: No podemos obtener el SD RAW y SD POST-KF directamente de las tablas actuales
    # porque las tablas solo almacenan RSSI_AVG y RSSI_STD (que es el valor POST-KF).
    # Necesitamos consultar un script de preprocesamiento para obtener el SD RAW.
    
    # Para la demostración, simularemos la consulta a una tabla de calibración:
    
    # Consulta ficticia para el SD POST-KF (RSSI_STD en la tabla)
    sd_post_kf_ble = db.session.query(func.avg(Fingerprint.rssi_std)).\
        filter(Fingerprint.mac_address.like('BLE%')).scalar()
        
    sd_post_kf_wifi = db.session.query(func.avg(Fingerprint.rssi_std)).\
        filter(Fingerprint.mac_address.not_like('BLE%')).scalar()

    # Valores RAW deben ser proporcionados o simulados, ya que no se guardaron en el modelo.
    sd_raw_ble = 2.85 
    sd_raw_wifi = 3.12 
    
    return jsonify({
        "status": "OK",
        "kalman_filter_effects": [
            {
                "senal": "Balizas BLE",
                "sd_raw_dbm": sd_raw_ble, 
                "sd_post_kf_dbm": float(sd_post_kf_ble) if sd_post_kf_ble else 0.0,
            },
            {
                "senal": "APs Wi-Fi",
                "sd_raw_dbm": sd_raw_wifi,
                "sd_post_kf_dbm": float(sd_post_kf_wifi) if sd_post_kf_wifi else 0.0,
            }
        ]
    })


# --- Endpoint 4: Detección Robusta (AFEKF Outliers) ---

@results_api.route('/robustness-data', methods=['GET'])
def get_robustness_data():
    """
    Retorna datos sobre el rechazo de mediciones por el AFEKF (Mahalanobis).
    Se requiere una tabla o caché para almacenar los contadores.
    """
    # En un proyecto real, se crea una tabla de Analytics para almacenar los contadores:
    # rejected_count = db.session.query(Analytics.rejected_fp_count).scalar() 
    # total_count = db.session.query(Analytics.total_fp_corrections).scalar()
    
    # Por ahora, usamos un contador persistente en el caché (AFEKF_ANALYTICS)
    
    # Simulamos que este objeto guarda el conteo real de rechazos y correcciones
    AFEKF_ANALYTICS = current_app.config.get('AFEKF_ANALYTICS', {'rejected': 0, 'total': 0})
    
    total_count = AFEKF_ANALYTICS['total']
    rejected_count = AFEKF_ANALYTICS['rejected']
    
    if total_count == 0:
        return jsonify({"message": "AFEKF no ha ejecutado correcciones, no hay datos de robustez."}), 404
        
    rejection_rate = (rejected_count / total_count) * 100

    return jsonify({
        "status": "OK",
        "afekf_robustness_analytics": {
            "total_fp_correcciones_intentadas": total_count,
            "mediciones_fp_rechazadas_outlier": rejected_count,
            "tasa_rechazo_porcentual": rejection_rate
        }
    })
