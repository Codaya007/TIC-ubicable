import csv
import os
import numpy as np 
from flask import Flask
from typing import List, Dict, Any
from .models import db, ReferencePoint, Fingerprint
from ..algorithms.data_utils import aggregate_raw_data, load_processed_data

# El archivo de datos raw debe ubicarse en la carpeta 'data/'
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
RAW_DATA_FILE = os.path.join(DATA_DIR, 'raw_positioning_data.csv')

def initialize_db_and_load_data(app: Flask):
    """
    Punto de entrada principal para la inicialización de la DB y carga de datos.
    """
    with app.app_context():
        # Crea tablas si no existen
        db.create_all()

        if ReferencePoint.query.count() == 0:
            print(f"Iniciando procesamiento y carga del Radiomap desde {RAW_DATA_FILE}...")
            
            aggregated_data = aggregate_raw_data(RAW_DATA_FILE)

            if aggregated_data:
                load_processed_data(aggregated_data)
                print("Carga de datos de Radiomap completada.")
            else:
                print("ADVERTENCIA: Radiomap no cargado. Verifica el CSV y el parser.")