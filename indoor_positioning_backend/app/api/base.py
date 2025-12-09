from flask import Blueprint, request, jsonify

api = Blueprint('base', __name__)

@api.route('/', methods=['GET'])
@api.route('/health', methods=['GET'])
def health():
    # data = request.get_json()

    return jsonify({
        "status": "OK",
        "message":"Servicio funcionando"
    })
