from filterpy.kalman import ExtendedKalmanFilter
from typing import Dict, Any, Tuple
import numpy as np

# Diccionario para almacenar el objeto EKF por ID de dispositivo (CACHE en memoria)
# TODO: Añadir  persistencia en una db ràpida como Redis
KALMAN_STATE_CACHE: Dict[str, ExtendedKalmanFilter] = {}

class KalmanStateService:
    @staticmethod
    def get_ekf_instance(device_id: str, initial_pos: Tuple[float, float]) -> ExtendedKalmanFilter:
        """
        Devuelve la instancia EKF para un dispositivo. Si no existe, la inicializa 
        con el estado X y la covarianza P iniciales.
        """
        if device_id not in KALMAN_STATE_CACHE:
            # 1. Inicialización de la estructura
            # dim_x=4: [x, y, delta_SL, delta_psi]
            # dim_z=2: [x_fp, y_fp] (Medición de Fingerprinting)
            ekf = ExtendedKalmanFilter(dim_x=4, dim_z=2) 
            
            # 2. Inicialización del Estado X: Posición (last_x, last_y) y errores PDR iniciales (0.0)
            ekf.x = np.array([initial_pos[0], initial_pos[1], 0.0, 0.0])
            
            # 3. Inicialización de la Matriz P (Covarianza de Error): Alta incertidumbre inicial
            # Esto le dice al filtro que confíe poco en el estado inicial y espere corrección.
            ekf.P = np.diag([10.0, 10.0, 1.0, 1.0])
            
            KALMAN_STATE_CACHE[device_id] = ekf
        
        return KALMAN_STATE_CACHE[device_id]

    @staticmethod
    def save_ekf_instance(device_id: str, ekf: ExtendedKalmanFilter):
        """
        Almacena el estado actual del EKF (X y P) después de la fusión.
        """
        # Guardamos la instancia completa: estado (X) y la incertidumbre (P)
        KALMAN_STATE_CACHE[device_id] = ekf

    @staticmethod
    def reset_state(device_id: str):
        """
        Fuerza el reinicio del estado de un usuario.
        En casos de error o después de inactividad prolongada
        """
        if device_id in KALMAN_STATE_CACHE:
            del KALMAN_STATE_CACHE[device_id]