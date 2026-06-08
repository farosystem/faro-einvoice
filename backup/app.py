from flask import Flask, request
from flask_cors import CORS
from flask_restful import Api, Resource

from config import Config

import modules


app = Flask(__name__)
app.config.from_object(Config)
CORS(app, resources={r"/*": {"origins": "*", "supports_credentials": True}})
api = Api(app)


class test(Resource):
    def get(self):
        """GET test"""
        try:
            data = request.form
            return modules.Modules().test(data)
        except Exception as e:
            return {"result": False, "response": [], "details": str(e)}


class get_document(Resource):
    def post(self):
        """POST get_document"""
        try:
            data = request.form
            return modules.Modules().get_document(data)
        except Exception as e:
            return {"result": False, "response": [], "details": str(e)}


class send_document(Resource):
    def post(self):
        """POST send_document"""
        try:
            data = request.get_json()
            print(data)
            return modules.Modules().send_document(data)
        except Exception as e:
            return {"result": False, "response": [], "details": str(e)}


api.add_resource(test, "/test")
api.add_resource(get_document, "/get/document")
api.add_resource(send_document, "/send/document")

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=80)
