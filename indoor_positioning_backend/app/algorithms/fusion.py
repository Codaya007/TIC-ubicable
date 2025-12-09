import numpy as np
from filterpy.kalman import ExtendedKalmanFilter
from filterpy.stats import mahalanobis # Para la detección de outliers
from ..services.kalman_state_service import KalmanStateService 
from typing import Tuple, Optional

# --- Parámetros de Calibración ---
# Umbral Chi-cuadrado para rechazo de outliers (95% de confianza para dim_z=2)
CHISQ_THRESHOLD = 5.991 

# Varianza base del error del PDR (Valores empíricos)
SIGMA_SL_SQ_BASE = 0.005  # m^2/paso^2 (Varianza del error de longitud del paso)
SIGMA_PSI_SQ_BASE = 0.003 # rad^2/paso^2 (Varianza del error de rumbo)


# Funciones Jacobianas y de Transición (Predicción PDR)
def f_model(x_k: np.ndarray, SL: float, psi: float) -> np.ndarray:
    """
    Función de transición de estado no lineal (PDR). 
    Predice el estado k+1 desde el estado k.
    Estado: [x, y, delta_SL, delta_psi]
    """
    x, y, dSL, dPsi = x_k
    
    # Ecuaciones de movimiento PDR (incluyendo errores dSL y dPsi para autocorrección)
    new_x = x + (SL + dSL) * np.sin(psi + dPsi)
    new_y = y + (SL + dSL) * np.cos(psi + dPsi)
    
    # Los errores de PDR (dSL, dPsi) se modelan como constantes (Random Walk base)
    return np.array([new_x, new_y, dSL, dPsi])


def F_jacobian(x_k: np.ndarray, SL: float, psi: float) -> np.ndarray:
    """
    Matriz Jacobiana F del modelo de movimiento PDR. Linealiza f_model.
    """
    x, y, dSL, dPsi = x_k
    
    # Cálculo de términos angulares y radio efectivo
    cos_p = np.cos(psi + dPsi)
    sin_p = np.sin(psi + dPsi)
    R = SL + dSL

    # Matriz 4x4 (Derivadas parciales de f_model respecto a [x, y, dSL, dPsi])
    F = np.eye(4)
    # d(new_x)/d(dSL) = sin(psi + dPsi)
    F[0, 2] = sin_p
    # d(new_x)/d(dPsi) = R * cos(psi + dPsi)
    F[0, 3] = R * cos_p
    # d(new_y)/d(dSL) = cos(psi + dPsi)
    F[1, 2] = cos_p
    # d(new_y)/d(dPsi) = -R * sin(psi + dPsi)
    F[1, 3] = -R * sin_p
    
    return F


def h_model(x_k: np.ndarray) -> np.ndarray:
    """
    Función de observación (Medición = Posición). Mapea el estado a la medición esperada.
    """
    # El FP (Medición Z) mide directamente la posición x, y del estado.
    return np.array([x_k[0], x_k[1]])


# Matriz Jacobiana H: La medición es directamente x e y.
H_STATIC = np.array([
    [1., 0., 0., 0.],
    [0., 1., 0., 0.]
])


# --- Función Principal de Fusión ---
def run_afekf_fusion(device_id: str, last_x: float, last_y: float, pdr_data: dict, x_fp: Optional[float], y_fp: Optional[float], fp_error: float) -> Tuple[float, float]:
    """
    Ejecuta el ciclo de Predicción PDR y Actualización Robusta FP.
    
    :param fp_error: Error métrico de la predicción FP/XGBoost (sigma_fp).
    """
    
    # 1. Carga del EKF (incluye inicialización si es la primera vez)
    ekf = KalmanStateService.get_ekf_instance(device_id, (last_x, last_y))

    SL_k = pdr_data['stepLength']
    psi_k = pdr_data['heading']
    
    # --- 2. FASE DE PREDICCIÓN (AFEKF - Adaptación Q) ---

    # Adaptación Q: Ajusta la matriz de covarianza del proceso PDR.
    # La incertidumbre aumenta con la longitud del paso y es direccional.
    
    # Varianza del ruido PDR ajustada por el vector de movimiento
    ekf.Q = np.diag([
        (SL_k * np.sin(psi_k))**2 * SIGMA_SL_SQ_BASE, # Ruido X
        (SL_k * np.cos(psi_k))**2 * SIGMA_SL_SQ_BASE, # Ruido Y
        SIGMA_SL_SQ_BASE,
        SIGMA_PSI_SQ_BASE
    ])

    # Ejecutar la predicción
    ekf.predict_nonlinear(f_model, F_jacobian, fx_args=(SL_k, psi_k), Fx_args=(SL_k, psi_k))

    # --- 3. FASE DE ACTUALIZACIÓN (CORRECCIÓN ROBusta) ---
    
    if x_fp is not None and y_fp is not None:
	    # Acceder al diccionario de analítica
        analytics = current_app.config['AFEKF_ANALYTICS']

        z = np.array([[x_fp], [y_fp]])
        
        # A. Adaptación R: Matriz de Ruido de la Medición (Fingerprinting)
        # Se establece R basándose en el error reportado por XGBoost/FP.
        R_variance = fp_error**2
        ekf.R = np.diag([R_variance, R_variance])
        
        # B. Detección Robusta (Mahalanobis)
        
        # 1. Calcular la Distancia de Mahalanobis al cuadrado (D_sq)
        # Mide la probabilidad de que Z sea consistente con la predicción (teniendo en cuenta P y R).
        
        # Necesitamos la sub-matriz P para [x, y] (los primeros 2x2 elementos)
        P_pos = ekf.P[0:2, 0:2] 
        # Residuo (innovación) entre la medición (z) y la predicción (ekf.x[0:2])
        y = z - ekf.x[0:2].reshape(2, 1) 
        
        # Matriz de Covarianza de Innovación (S) = H P H^T + R
        # Como H es la identidad, S ≈ P + R
        S = P_pos + ekf.R
        
        try:
            # D_sq = y^T * S^-1 * y
            mahalanobis_sq = mahalanobis(y, S)
        except np.linalg.LinAlgError:
            # Si S no es invertible (raro), asumimos que la medición es mala.
            mahalanobis_sq = CHISQ_THRESHOLD + 1 

        is_outlier = mahalanobis_sq > CHISQ_THRESHOLD
        analytics['total'] += 1 # Contar intento de corrección

        if not is_outlier:
            # Si NO es un outlier, aplicamos la corrección (Actualización)
            ekf.update(z, H_STATIC, h_model)
        else:
	        analytics['rejected'] += 1 # Contar rechazo
            # Si SÍ es un outlier, el filtro ignora esta medición ruidosa/saltarina y confía en el PDR (predicción).

        current_app.config['AFEKF_ANALYTICS'] = analytics

    # --- 4. Devolver y Guardar el Estado ---
    KalmanStateService.save_ekf_instance(device_id, ekf)
    
    # Posición final fusionada
    fused_x = ekf.x[0]
    fused_y = ekf.x[1]

    # CÁLCULO DINÁMICO DE LA PRECISIÓN (A partir de la Matriz P)
    
    # Varianzas de la posición (elementos diagonales P[0,0] y P[1,1])
    sigma_x_sq = ekf.P[0, 0]
    sigma_y_sq = ekf.P[1, 1]
    
    # Precisión (RMSE de la Posición en metros)
    accuracy_m = np.sqrt(sigma_x_sq + sigma_y_sq)

    # Guardar el estado para la siguiente iteración
    KalmanStateService.save_ekf_instance(device_id, ekf)

    return fused_x, fused_y, accuracy_m
