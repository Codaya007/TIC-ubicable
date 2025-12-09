from flask import Blueprint, request, jsonify
from ..algorithms.localization import xgboost_positioning 
from ..algorithms.fusion import run_afekf_fusion 
from ..db.models import ReferencePoint, Fingerprint
# Con 'Optional' los valores pueden ser None
from typing import Optional, Tuple 

api = Blueprint('api', __name__)

@api.route('/fusion_position', methods=['POST'])
def fusion_position():
    data = request.get_json()

    print(data)

    if not data or 'rssiVector' not in data or 'pdrData' not in data or 'deviceId' not in data:
        return jsonify({
            "status": "ERROR", 
            "message": "Datos de entrada incompletos"
        }), 400

    rssi_vector = data['rssiVector']
    pdr_data = data['pdrData']
    device_id = data['deviceId']
    last_pos = data.get('lastPosition', {'x': 0, 'y': 0})

    # Inicializar las variables de Fingerprinting con valores seguros (None o 0.0)
    x_fp: Optional[float] = None
    y_fp: Optional[float] = None
    fp_error: float = 999.0  # Error alto por defecto si el FP falla
    fp_certainty: float = 0.0 # Certeza cero por defecto

    # FASE 1: POSICIONAMIENTO ABSOLUTO (XGBOOST/FP)
    try:
        x_fp, y_fp, fp_error, fp_certainty = xgboost_positioning(rssi_vector)
        
    except Exception as e:
        # Si el FP falla (ej. modelo no entrenado, pocos beacons visibles), el AFEKF debe ejecutar solo la predicción PDR
        print(f"Error en Fingerprinting (XGBoost): {e}. Saltando corrección FP.")
        
    # FASE 2: FUSIÓN AFEKF (PREDICCIÓN + CORRECCIÓN ROBUSTA)
    # Se pasa fp_error (el error métrico de XGBoost) como el valor sigma_z del FP
    x_fused, y_fused, accuracy_m = run_afekf_fusion(
            device_id, 
            last_pos['x'], last_pos['y'], 
            pdr_data, 
            x_fp, y_fp, fp_error
        )

    return jsonify({
        "status": "OK",
        "x": float(x_fused),
        "y": float(y_fused),
        "accuracy": float(accuracy_m), 
        
        # --- DATOS DE DEPURACIÓN ---
        "debug_fp_x": x_fp,
        "debug_fp_y": y_fp,
        "debug_fp_error": fp_error,
        "debug_fp_certainty": fp_certainty
    })