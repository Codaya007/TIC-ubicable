import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY')
    # Configuración de PostgreSQL (PostGIS)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DB_URL') or 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Parámetros del algoritmo de Posicionamiento (Configuración inicial)
    K_NEIGHBORS = 4
