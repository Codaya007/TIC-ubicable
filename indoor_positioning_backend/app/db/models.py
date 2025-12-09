from flask_sqlalchemy import SQLAlchemy

# Inicializamos la instancia de SQLAlchemy (sin aplicación, se inicializa después)
db = SQLAlchemy()

# Tabla de Puntos de Referencia (RPs)
class ReferencePoint(db.Model):
    __tablename__ = 'reference_points'
    id = db.Column(db.Integer, primary_key=True)
    rp_id = db.Column(db.String(64), unique=True, index=True)
    x_coord = db.Column(db.Float) # Coordenada de salida X para XGBoost
    y_coord = db.Column(db.Float) # Coordenada de salida Y para XGBoost

    # Relación con las huellas dactilares (RSSI)
    fingerprints = db.relationship('Fingerprint', backref='point', lazy='dynamic')

# Tabla de Huellas Dactilares (Fingerprints) - El Radiomap
class Fingerprint(db.Model):
    __tablename__ = 'fingerprints'
    id = db.Column(db.Integer, primary_key=True)
    rp_id = db.Column(db.Integer, db.ForeignKey('reference_points.id'))
    mac_address = db.Column(db.String(17)) # Acepta MACs de BLE y WiFi
    rssi_avg = db.Column(db.Float)       # RSSI Promedio (Entrada para XGBoost)
    rssi_std = db.Column(db.Float)       # Desviación Estándar (Usado para estimar la calidad de R)
    
    # Clave compuesta única: (RP, MAC)
    __table_args__ = (db.UniqueConstraint('rp_id', 'mac_address', name='_rp_mac_uc'),)