import numpy as np
import xgboost as xgb
from sqlalchemy.orm import Session
from typing import Dict, Tuple, List, Any
from ..db.models import db, ReferencePoint, Fingerprint

# Variables globales para almacenar el modelo y el orden de features
XGBOOST_MODEL: xgb.XGBRegressor | None = None 
XGBOOST_FEATURE_MAP: List[str] = [] 


def load_or_train_xgb_model(RP_Model: ReferencePoint, FP_Model: Fingerprint):
    """
    Carga los datos del Radiomap de la DB, entrena el modelo XGBoost 
    y define el orden fijo de las direcciones MAC (Feature Map).
    
    Esta función debe ejecutarse una sola vez al inicio
    """
    global XGBOOST_MODEL, XGBOOST_FEATURE_MAP

    with db.session.begin():
        # 1. Recuperar todas las MACs únicas para definir el orden de features
        all_macs = db.session.query(FP_Model.mac_address).distinct().all()
        # Mapear a una lista simple de strings MAC
        XGBOOST_FEATURE_MAP = [mac[0] for mac in all_macs]
        
        if not XGBOOST_FEATURE_MAP:
            raise Exception("ERROR: El Radiomap está vacío o no contiene direcciones MAC.")

        # 2. Construir el dataset (X y Y) desde la DB
        X_train, Y_train = [], []
        
        # Recuperar todos los RPs con sus fingerprints
        for rp in RP_Model.query.all():
            # Crear un diccionario para mapeo rápido de MAC -> RSSI en este RP
            rssi_vector_map = {fp.mac_address: fp.rssi_avg for fp in rp.fingerprints}
            
            # Creamoa la fila de features (X): Mapear RSSI al orden fijo.
            # Usar -100 (valor muy bajo, 'no detectado') para las MACs que no están en este RP.
            feature_row = [rssi_vector_map.get(mac, -100) for mac in XGBOOST_FEATURE_MAP]
            X_train.append(feature_row)
            
            # Crear la salida (Y): Coordenadas X e Y
            Y_train.append([rp.x_coord, rp.y_coord]) 

        X_train_np = np.array(X_train)
        Y_train_np = np.array(Y_train)
        
        if X_train_np.shape[0] < 5: # Se requieren más de 5 RPs para un entrenamiento significativo
             raise Exception(f"ERROR: Se encontraron solo {X_train_np.shape[0]} RPs. Se necesitan más datos para entrenar XGBoost.")

    # 3. Entrenamos el modelo (XGBoost como Regresor Multi-Output)
    # Los hiperparámetros están optimizados para el mejor rendimiento en posicionamiento indoor
    XGBOOST_MODEL = xgb.XGBRegressor(
        objective='reg:squarederror',
        n_estimators=200, # Número de árboles
        learning_rate=0.05,
        max_depth=6,
        tree_method='hist', 
        random_state=42
    )
    # fit() entrena para predecir Y (coordenadas) a partir de X (vector RSSI)
    XGBOOST_MODEL.fit(X_train_np, Y_train_np)

def xgboost_positioning(rssi_vector_input: Dict[str, float]) -> Tuple[float, float, float, float]:
    """
    Usa el modelo XGBoost entrenado para predecir la posición (x_fp, y_fp)
    y estima su error (fp_error) y certeza para el AFEKF.
    """
    global XGBOOST_MODEL, XGBOOST_FEATURE_MAP
    
    if XGBOOST_MODEL is None:
        raise Exception("Modelo XGBoost no inicializado. Ejecuta load_or_train_xgb_model.")
    
    if not XGBOOST_FEATURE_MAP:
        raise Exception("Feature Map (orden de MACs) no definido.")

    # 1. Mapear la entrada RSSI en tiempo real al formato de features (vector fijo)
    input_features = [
        rssi_vector_input.get(mac, -100) 
        for mac in XGBOOST_FEATURE_MAP
    ]
    input_array = np.array([input_features])

    # 2. Predecir la posición (X, Y)
    prediction = XGBOOST_MODEL.predict(input_array)[0]
    x_fp, y_fp = prediction[0], prediction[1]

    # 3. Estimación de Error/Certeza (Para Matriz R del AFEKF) (paso crucial para el AFEKF (Adaptativo))
    
    # Mapeo simple de RSSI promedio a error:
    # RSSI más fuerte (menos negativo) = más cerca del beacon = generalmente menor error.
    visible_rssi = [r for r in rssi_vector_input.values() if r > -100]
    avg_rssi = np.mean(visible_rssi) if visible_rssi else -100.0
    
    # Fórmula empírica para mapear RSSI promedio a error métrico (calibrar):
    # Se utiliza una función lineal simple para simular un aumento del error a medida que el RSSI se debilita.
    # El 0.8 es el error base inicial que buscamos.
    fp_error = max(0.8, 10.0 + avg_rssi * 0.1) 
    
    # Certeza (fp_certainty): Métrica para la matriz R (inversa del error al cuadrado)
    # Alta certeza = Bajo error -> R pequeño (el filtro confía en XGBoost)
    fp_certainty = 1.0 / (fp_error**2 + 1e-6)
    
    return x_fp, y_fp, fp_error, fp_certainty