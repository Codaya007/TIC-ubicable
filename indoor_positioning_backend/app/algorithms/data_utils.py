import json
import csv
import numpy as np
import os
from typing import Dict, List, Any, Tuple
from sqlalchemy.exc import IntegrityError
from ..db.models import db, ReferencePoint, Fingerprint 

def _load_and_normalize(rssi_string: str) -> Dict[str, Any]:
    """
    Carga el string JSON y maneja el formato de comillas dobles del CSV.
    """
    if not rssi_string:
        return {}
        
    try:
        # Paso 1: Reemplazar el escape de comillas (común en CSVs)
        cleaned_string = rssi_string.replace('""', '"')
        
        # Paso 2: json.loads convierte 'null' (JSON) a None (Python)
        signals_dict: Dict[str, Any] = json.loads(cleaned_string)
        
        return signals_dict if isinstance(signals_dict, dict) else {}

    except json.JSONDecodeError as e:
        # En caso de error, devolvemos un objeto vacío
        return {}
    except (AttributeError, TypeError):
        # Manejo de otros errores
        return {}


def _extract_rssi_from_signal_object(signal_object: Dict[str, Any]) -> List[float]:
    """Extrae y convierte la lista de RSSI a float desde el objeto de señal."""
    rssi_values: List[float] = []
    
    if isinstance(signal_object, dict) and 'rssi' in signal_object:
        rssi_raw_list = signal_object['rssi']
        
        if isinstance(rssi_raw_list, list):
            for val_str in rssi_raw_list:
                try:
                    # Convertir a float
                    rssi_values.append(float(val_str))
                except (ValueError, TypeError):
                    continue
                    
    return rssi_values


def parse_ble_string(ble_string: str) -> Dict[str, List[float]]:
    """
    Parsea la señal BLE (diccionario anidado) y extrae RSSI por MAC.
    Podría extenderse para guardar 'major' y 'minor' en el futuro.
    """
    ble_dict = _load_and_normalize(ble_string)
    parsed_data: Dict[str, List[float]] = {}
    
    for mac_key, signal_object in ble_dict.items():
        rssi_values = _extract_rssi_from_signal_object(signal_object)
        if rssi_values:
            # Usamos la MAC que está DENTRO del objeto, no la clave (aunque suelen ser iguales)
            if 'mac' in signal_object:
                parsed_data[signal_object['mac']] = rssi_values
            
    return parsed_data


def parse_wifi_string(wifi_string: str) -> Dict[str, List[float]]:
    """
    Parsea la señal WiFi (diccionario anidado) y extrae RSSI por MAC.
    """
    wifi_dict = _load_and_normalize(wifi_string)
    parsed_data: Dict[str, List[float]] = {}
    
    for mac_key, signal_object in wifi_dict.items():
        rssi_values = _extract_rssi_from_signal_object(signal_object)
        if rssi_values:
            if 'mac' in signal_object:
                parsed_data[signal_object['mac']] = rssi_values
                
    return parsed_data


def combine_rssi_data(row: Dict[str, Any]) -> Dict[str, List[float]]:
    """
    Combina y parsea RSSI de BLE y WiFi de forma modular para una sola fila.
    """
    
    ble_data = parse_ble_string(row.get('ble_signals', '{}'))
    wifi_data = parse_wifi_string(row.get('wifi_signals', '{}'))

    # Combinar los dos diccionarios (BLE tiene prioridad si hay colisiones, aunque no debería haber)
    combined_data = ble_data.copy()
    for mac, rssi_list in wifi_data.items():
        if mac in combined_data:
            # Si hay una MAC duplicada, combinamos sus listas de RSSI
            combined_data[mac].extend(rssi_list)
        else:
            combined_data[mac] = rssi_list
            
    return combined_data


def read_raw_csv(csv_path: str) -> List[Dict[str, Any]]:
    """
    Lee el archivo CSV de datos brutos y retorna una lista de diccionarios por fila.
    """
    rows = []
    
    # Columnas que necesitamos para el procesamiento (basadas en el formato de tu CSV)
    expected_cols = ['x', 'y', 'ble_signals', 'wifi_signals']
    
    try:
        with open(csv_path, mode='r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                filtered_row = {}
                valid_row = True
                
                # Mapear solo las columnas relevantes
                for col in expected_cols:
                    if col in row:
                        filtered_row[col] = row[col]
                    else:
                        # Si falta una columna crítica, marcamos la fila como inválida
                        if col in ['x', 'y']:
                            valid_row = False
                
                # Solo procesar si las coordenadas existen y son válidas
                if valid_row and filtered_row.get('x') and filtered_row.get('y'):
                     # Intenta convertir las coordenadas inmediatamente para asegurar la validez
                    try:
                        float(filtered_row['x'].strip())
                        float(filtered_row['y'].strip())
                        rows.append(filtered_row)
                    except ValueError:
                        # Ignorar filas donde x o y no son numéricos
                        continue

    except FileNotFoundError:
        print(f"Error: CSV no encontrado en {csv_path}")
    except Exception as e:
        print(f"Error al leer el CSV: {e}")
        
    return rows


def aggregate_raw_data(raw_csv_path: str) -> Dict[str, Dict[str, List[float]]]:
    """
    Lee los datos brutos, parsea los strings JSON de RSSI y agrupa todas las 
    lecturas por la coordenada única (X, Y) [RP].
    
    Retorna: {'X_Y': {'MAC_ADDRESS': [RSSI_1, RSSI_2, ...], ...}, ...}
    """
    raw_data = read_raw_csv(raw_csv_path)
    rp_readings: Dict[str, Dict[str, List[float]]] = {}

    for row in raw_data:
        # La clave del RP debe ser consistente para la agregación
        try:
            x = float(row['x'].strip())
            y = float(row['y'].strip())
            rp_key = f"{x}_{y}"
        except ValueError:
            continue

        # 1. Obtener lecturas de RSSI (BLE + WiFi)
        # Reutilizamos combine_rssi_data para usar los parsers especializados
        ble_data = parse_ble_string(row.get('ble_signals', '{}'))
        wifi_data = parse_wifi_string(row.get('wifi_signals', '{}'))
        
        current_readings = ble_data.copy()
        current_readings.update(wifi_data) # Unificar ambos diccionarios

        if rp_key not in rp_readings:
            rp_readings[rp_key] = {}
        
        # 2. Consolidar todas las lecturas para cada MAC en el RP_key
        for mac, rssi_list in current_readings.items():
            if mac not in rp_readings[rp_key]:
                rp_readings[rp_key][mac] = []
            
            # Aseguramos que solo añadimos lecturas válidas
            if rssi_list:
                rp_readings[rp_key][mac].extend(rssi_list)
            
    return rp_readings


def load_processed_data(aggregated_data: Dict[str, Dict[str, List[float]]]):
    """
    Calcula Media (RSSI_avg) y Desviación Estándar (RSSI_std) y guarda 
    los datos procesados en las tablas ReferencePoint y Fingerprint.
    """
    
    # Mínimo de lecturas para considerarlas válidas, según tu metodología (al menos 5)
    MIN_READINGS_PER_FINGERPRINT = 5 
    
    try:
        for rp_key, mac_data in aggregated_data.items():
            x_str, y_str = rp_key.split('_')
            x, y = float(x_str), float(y_str)

            # 1. Crear el Punto de Referencia (RP)
            rp = ReferencePoint(
                rp_id=rp_key, 
                x_coord=x, 
                y_coord=y
            )
            db.session.add(rp)
            # db.session.flush() es necesario para obtener el rp.id antes de los fingerprints
            db.session.flush() 

            # 2. Crear los Fingerprints (RSSI promedio y SD)
            for mac, rssi_list in mac_data.items():
                if len(rssi_list) >= MIN_READINGS_PER_FINGERPRINT: 
                    # Calcula las estadísticas (numpy es eficiente aquí)
                    rssi_avg = np.mean(rssi_list)
                    rssi_std = np.std(rssi_list) 
                    
                    fp = Fingerprint(
                        rp_id=rp.id,
                        mac_address=mac,
                        rssi_avg=rssi_avg,
                        rssi_std=rssi_std
                    )
                    db.session.add(fp)
                
        db.session.commit()
    
    except IntegrityError as e:
        db.session.rollback()
        print(f"Error de integridad en la base de datos durante la carga: {e}")
    except Exception as e:
        db.session.rollback()
        print(f"Error desconocido durante la carga de datos procesados: {e}")