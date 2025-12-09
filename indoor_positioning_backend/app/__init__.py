from flask import Flask
from dotenv import load_dotenv
import os

#Cargamos variables de entorno
load_dotenv()

# Módulos adicionales
from .config import Config
# Inicialización diferida de la DB: La instancia de db ya está creada en models.py, aquí la inicializamos
from .db.models import db, ReferencePoint, Fingerprint # Importa la instancia de SQLAlchemy
from .db.setup import initialize_db_and_load_data
from .api.positioning import api as positioning_bp
from .algorithms.localization import load_or_train_xgb_model
#from flask_sqlalchemy import SQLAlchemy

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Inicializar extensiones de Flask
    db.init_app(app)

    # diccionario para guardar contadores de analítica
    app.config['AFEKF_ANALYTICS'] = {'rejected': 0, 'total': 0}

    # Registro de Blueprints (Rutas API)
    from app.api.base import api as base_bp
    from app.api.positioning import api as positioning_bp
    from app.api.results import results_api as results_bp

    # 1. Registro del Blueprint de Posicionamiento (endpoints del móvil)
    app.register_blueprint(base_bp, url_prefix='/')
    app.register_blueprint(positioning_bp, url_prefix='/api')
    app.register_blueprint(results_bp, url_prefix='/api/results')

    # TODO: En prod usar Flask-Migrate (Alembic)
    with app.app_context():
        # Creamos la estructura de la base de datos si no existe
        db.create_all()
        print("Tablas creadas")

        # Creamos tablas y cargamos el radiomap (datos offline)
        initialize_db_and_load_data(app)
        print("Datos cargados RADIOMAP")
        
        # ENTRENAR/CARGAR EL MODELO XGBOOST (ML)
        print("Entrenando/Cargando modelo XGBoost para posicionamiento absoluto...")
        try:
            # Lee los datos cargados de la DB y entrena el modelo
            load_or_train_xgb_model(ReferencePoint, Fingerprint)
            print("Modelo XGBoost cargado exitosamente.")
        except Exception as e:
            # Si esta fase falla, la fusión no puede ocurrir.
            print(f"ERROR CRÍTICO: No se pudo entrenar o cargar el modelo XGBoost. {e}")

    return app
