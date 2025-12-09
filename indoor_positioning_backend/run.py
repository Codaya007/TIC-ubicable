from dotenv import load_dotenv
load_dotenv() # Cargar variables del archivo .env al entorno

from app import create_app, db
from app.db.models import ReferencePoint, Fingerprint 

# Crea la instancia de la aplicación Flask
app = create_app()

# Asegura que el entorno de shell de Flask conozca la aplicación 
# y los modelos de la base de datos para comandos como 'flask shell' o migraciones.
@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'ReferencePoint': ReferencePoint, 'Fingerprint': Fingerprint}

if __name__ == '__main__':
    # Inicia el servidor de desarrollo
    # Nota: En un entorno de producción, se usaría Gunicorn
    app.run(host='0.0.0.0', port=5000, debug=True)
