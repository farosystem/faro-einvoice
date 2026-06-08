from datetime import datetime
import json
import requests

from app import app

from pymongo import MongoClient


class Modules:

    def __init__(self):
        print("TYEST")
        self.endpoint_api_ = app.config["ENDPOINT_API_FE"]
        self.user = app.config["USER"]
        self.user_pass = app.config["USER_PASS"]
        self.client_code = app.config["CLIENT_CODE"]
        self.mongo_client = MongoClient(
            "mongodb+srv://usr_faro_admin:FARO6eZk348ERnLz2023@clusterfaro.bqiflf2.mongodb.net/?retryWrites=true&w=majority"
        )
        self.db_connection = self.mongo_client.dev

        invoices_parameters = self.db_connection.facturasparametros

        self.document_types = list(invoices_parameters.find({"type": "documentTypes"}))

        self.sale_conditions = list(
            invoices_parameters.find({"type": "saleConditions"})
        )

        self.payment_methods = list(
            invoices_parameters.find({"type": "paymentMethods"})
        )

        self.currency_types = list(invoices_parameters.find({"type": "currencyTypes"}))

    def find_parameter(self, id, data):
        if any(x for x in data if x == id):
            return True
        else:
            return False

    def test(self, data):
        return {"result": True, "response": "RUN TEST!"}

    def macro_api(self, type, method, url, headers={}, payload={}):

        payload = json.dumps(payload)

        response = requests.request(
            method, f"{self.endpoint_api_}{url}", headers=headers, data=payload
        )

        try:
            if type == "JSON":
                return {"result": True, "response": response.json()}
            elif type == "TEXT":
                return {"result": True, "response": response.text}
            else:
                return {"result": False}
        except:
            return {"result": False}

    def get_document(self, data):
        response = {
            "result": False,
            "response": "Error when trying to run get_document!",
        }

        document_num_consecutive = data.get("document_num_consecutive", False)
        document_pass = data.get("document_pass", False)
        if document_num_consecutive and document_pass:
            call_get_document = self.macro_api(
                "JSON",
                "POST",
                f"api/ConsultaDocumento",
                headers={
                    "Usuario": self.user,
                    "UsuarioClave": self.user_pass,
                    "CodigoCliente": self.client_code,
                    "NumeroConsecutivo": document_num_consecutive,
                    "Clave": document_pass,
                },
            )
            if call_get_document["result"]:
                return call_get_document

            return response
        else:
            return {
                "result": False,
                "response": "The 'document_num_consecutive' or 'document_pass' key was not provided in the body structure",
            }

    def send_document(self, data):

        response = {
            "result": False,
            "response": "Error when trying to run get_document!",
        }

        receiver_id_num = data.get("receiver_id_num", False)

        document_type = data.get("document_type", False)
        sale_condition = data.get("sale_condition", False)
        payment_method = data.get("payment_method", False)
        currency_type = data.get("currency_type", False)
        info_referency = data.get("info_referency", None)
        items = data.get("items", False)

        if (
            receiver_id_num != False
            and document_type != False
            and sale_condition != False
            and payment_method != False
            and currency_type != False
            and items != False
        ):

            if self.find_parameter(document_type, self.document_types):
                return {
                    "result": False,
                    "response": f"Document type code:{document_type} does not exist",
                }

            if self.find_parameter(sale_condition, self.sale_conditions):
                return {
                    "result": False,
                    "response": f"Sale condition code:{sale_condition} does not exist",
                }

            if self.find_parameter(payment_method, self.payment_methods):
                return {
                    "result": False,
                    "response": f"Payment method code:{payment_method} does not exist",
                }

            if self.find_parameter(currency_type, self.currency_types):
                return {
                    "result": False,
                    "response": f"Currency type code:{currency_type} does not exist",
                }

            if not isinstance(items, list):
                return {"result": False, "response": "Items type must be List"}

            if len(items) <= 0:
                return {"result": False, "response": "Items length must be > 0"}

            clients_collection = self.db_connection.clientes
            items_collection = self.db_connection.materiasprimas
            invoices_emited = self.db_connection.facturasemitidas
            client = clients_collection.find_one({"codigo": receiver_id_num})

            if client:
                email = client["correos"]

                if len(email) > 0:
                    email = email[0]["email"]

                    items_cleaned = []

                    for item in items:
                        # Use the item data directly from the frontend instead of database lookup
                        item_cleaned = {
                            "EsServicio": 0,
                            "CodigoCabys": int(item["codigoCabys"]),
                            "CodigoTipo": [4],
                            "Codigo": ["0001"],
                            "PartidaArancelaria": "",
                            "Cantidad": int(item["cantidadArticulo"]),
                            "UnidadMedida": 1,
                            "UnidadMedidaComercial": "",
                            "Detalle": item["descripcion"] or item["nombre"],
                            "PrecioUnitario": item["precioCompra"],
                            "DescripcionExtra": "",
                            "Descuento": 0,
                            "DetalleDescuento": "",
                            "Descuentos": None,
                            "BaseImponible": 0,
                            "Impuestos": [
                                {
                                    "Codigo": 1,
                                    "CodigoTarifa": "8",
                                    "Tarifa": 13,
                                    "FactorIVA": 0,
                                    "MontoExportacion": 0,
                                    "Exoneracion": None,
                                }
                            ],
                        }
                        items_cleaned.append(item_cleaned)

                    payload = {
                        "CodigoCliente": self.client_code,
                        "DocElectronicos": [
                            {
                                "Encabezado": {
                                    "TipoDocumento": document_type,
                                    "SecuenciaControlada": 1,
                                    "NumeroConsecutivo": "",
                                    "Clave": "",
                                    "SecuenciaDocumento": 0,
                                    "Sucursal": 1,
                                    "Terminal": 1,
                                    "SituacionEnvio": 1,
                                    "CodigoActividad": "252001",
                                    "CantDeci": 2,
                                    "FechaEmision": str(datetime.now()),
                                    "Receptor": {
                                        "Nombre": client["nombre"],
                                        "IdentificacionTipo": client["tipoCodigo"],
                                        "IdentificacionNumero": client["codigo"],
                                        "NombreComercial": None,
                                        "CorreoElectronico": email,
                                        "CorreoElectronicoCC": "kervin@dspro.tech",
                                        "FaxArea": 0,
                                        "FaxNumero": 0,
                                    },
                                    "CondicionVenta": sale_condition,
                                    "PlazoCredito": 0,
                                    "MedioPago": [payment_method],
                                    "TipoCambio": 650,
                                    "CodigoMoneda": currency_type,
                                },
                                "LineasDetalle": items_cleaned,
                                "InformacionReferencia": info_referency,
                            }
                        ],
                    }

                    print(payload)

                    call_send_document = self.macro_api(
                        "JSON",
                        "POST",
                        f"api/RegistroDocumento",
                        headers={
                            "Usuario": self.user,
                            "UsuarioClave": self.user_pass,
                            "CodigoCliente": self.client_code,
                        },
                        payload=payload,
                    )

                    insert_data = call_send_document
                    insert_data["data"] = payload
                    insert_data["items"] = items

                    invoices_emited.insert_one(dict(insert_data))

                    if call_send_document["result"]:
                        return call_send_document
            else:
                return {
                    "result": False,
                    "response": f"Client code:{receiver_id_num} does not exist",
                }

            return response
        else:
            return {
                "result": False,
                "response": "Any key was not provided in the body structure",
            }
