import httpx
import logging
import time

from datetime import datetime
from typing import Union, Dict, Any
from pydantic import ValidationError
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId

from ..src.config import settings
from .models import EmitirFacturaRequest

logger = logging.getLogger(__name__)


class APIConsumer:
    def __init__(self):
        self.api_endpoint = settings.FE_API_ENDPOINT or ""
        self.api_user = settings.FE_USER or ""
        self.user_password = settings.FE_USER_PASSWORD or ""
        self.client_code = settings.FE_CLIENT_CODE or ""
        self.mongo_client = AsyncIOMotorClient(settings.MONGO_URI)
        self.mongo_db = self.mongo_client.get_database("dev")

        # Cache para respuestas de consultas a Hacienda
        # Formato: {cache_key: {"response": {...}, "timestamp": time.time()}}
        self.hacienda_cache: Dict[str, Dict[str, Any]] = {}
        self.cache_ttl_seconds = 600  # 10 minutos

    async def _request_external(
        self,
        path: str,
        additional_headers: Dict[str, str] = {},
        payload: Dict[str, Any] = {},
    ):
        """
        Método base para enviar peticiones a Azure.
        """
        base_url = self.api_endpoint.rstrip("/")
        url_final = f"{base_url}/{path.lstrip('/')}"

        headers = {
            "Usuario": str(self.api_user),
            "UsuarioClave": str(self.user_password),
            "CodigoCliente": str(self.client_code),
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        # Inyectar headers dinámicos (Clave, Consecutivo, etc.)
        if additional_headers:
            headers.update(additional_headers)

        try:
            async with httpx.AsyncClient(follow_redirects=True) as client:
                response = await client.post(
                    url_final,
                    headers=headers,
                    json=payload,
                    timeout=30.0,
                )

            if not response.is_success:
                logger.error(
                    f"Error {response.status_code} en {url_final} - {response.text}"
                )
                return {
                    "result": False,
                    "response": f"Error Azure ({response.status_code}): {response.text}",
                }

            return {"result": True, "response": response.json()}

        except Exception as e:
            logger.exception(f"Fallo de conexión con {path}")
            return {"result": False, "response": f"Fallo de red: {str(e)}"}

    def _get_cache_key(self, codigo_cliente: str, consecutivo: str, clave: str) -> str:
        """Genera una clave de cache basada en los datos del documento"""
        return f"{codigo_cliente}:{consecutivo}:{clave}"

    def _get_cached_response(self, cache_key: str) -> Dict[str, Any] | None:
        """Obtiene una respuesta del cache si existe y no ha expirado"""
        if cache_key not in self.hacienda_cache:
            return None

        cached_data = self.hacienda_cache[cache_key]
        age_seconds = time.time() - cached_data["timestamp"]

        # Si la cache expiró, eliminarla
        if age_seconds > self.cache_ttl_seconds:
            del self.hacienda_cache[cache_key]
            logger.info(f"Cache expirada para {cache_key}")
            return None

        logger.info(f"Cache HIT para {cache_key} (edad: {age_seconds:.0f}s)")
        return cached_data["response"]

    def _set_cache(self, cache_key: str, response: Dict[str, Any]) -> None:
        """Guarda una respuesta en el cache"""
        self.hacienda_cache[cache_key] = {
            "response": response,
            "timestamp": time.time(),
        }
        logger.info(f"Guardado en cache: {cache_key}")

    def _clear_cache_for_client(self, codigo_cliente: str) -> None:
        """Limpia el cache para un cliente específico"""
        keys_to_delete = [
            k for k in self.hacienda_cache.keys() if k.startswith(codigo_cliente + ":")
        ]
        for key in keys_to_delete:
            del self.hacienda_cache[key]
        logger.info(
            f"Cache limpiada para cliente {codigo_cliente}: {len(keys_to_delete)} entradas removidas"
        )

    def _normalize_document_payload(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            return payload

        normalized = payload.copy()
        for doc in normalized.get("DocElectronicos", []):
            if not isinstance(doc, dict):
                continue

            encabezado = doc.get("Encabezado")
            if isinstance(encabezado, dict):
                for fld in [
                    "TipoDocumento",
                    "Sucursal",
                    "Terminal",
                    "SituacionEnvio",
                    "CodigoActividad",
                    "PlazoCredito",
                    "TipoCambio",
                    "CodigoMoneda",
                    "NumeroConsecutivo",
                    "Clave",
                ]:
                    if fld in encabezado and encabezado[fld] is not None:
                        encabezado[fld] = str(encabezado[fld])

            # Mapear campos referencia_* a InformacionReferencia (para Notas de Débito)
            # Si vienen campos referencia_*, construir InformacionReferencia
            if (
                doc.get("referencia_clave_original")
                or doc.get("referencia_documento_original")
            ):
                tipo_doc = encabezado.get("TipoDocumento", "").strip() if encabezado else ""
                
                # Construir InformacionReferencia solo si es una ND (tipo 03)
                if tipo_doc == "03":
                    info_referencia = {
                        "TipoDoc": doc.get("referencia_tipo", "01"),
                        "Numero": doc.get("referencia_clave_original", ""),
                        "FechaEmision": doc.get("referencia_fecha_emision", ""),
                        "Codigo": doc.get("referencia_codigo", "02"),
                        "Razon": doc.get("referencia_razon", "Corrección de factura"),
                    }
                    doc["InformacionReferencia"] = info_referencia
                    
                    # Remover los campos referencia_* temporales ya que están en InformacionReferencia
                    for key in list(doc.keys()):
                        if key.startswith("referencia_"):
                            del doc[key]
                    
                    logger.info(
                        f"[ND MAPPER] InformacionReferencia construida para ND: {info_referencia['Numero'][:20]}..."
                    )

            lineas = doc.get("LineasDetalle", [])
            if isinstance(lineas, list):
                for line in lineas:
                    if not isinstance(line, dict):
                        continue
                    if "CodigoCabys" in line and line["CodigoCabys"] is not None:
                        line["CodigoCabys"] = str(line["CodigoCabys"])
                    if "CodigoTipo" in line and line["CodigoTipo"] is not None:
                        if isinstance(line["CodigoTipo"], (list, tuple)):
                            line["CodigoTipo"] = [str(x) for x in line["CodigoTipo"]]
                        else:
                            line["CodigoTipo"] = str(line["CodigoTipo"])
                    if "Codigo" in line and line["Codigo"] is not None:
                        if isinstance(line["Codigo"], (list, tuple)):
                            line["Codigo"] = [str(x) for x in line["Codigo"]]
                        else:
                            line["Codigo"] = str(line["Codigo"])
                    if (
                        "DescuentoMonto" not in line
                        or line.get("DescuentoMonto") is None
                    ):
                        line["DescuentoMonto"] = "0"
                    if "Descuento" in line and line["Descuento"] is not None:
                        line["Descuento"] = str(line["Descuento"])

                    imp_list = line.get("Impuestos", [])
                    if isinstance(imp_list, list):
                        for imp in imp_list:
                            if not isinstance(imp, dict):
                                continue
                            for imp_fld in [
                                "Codigo",
                                "CodigoTarifa",
                                "Tarifa",
                                "FactorIVA",
                                "Monto",
                                "MontoExportacion",
                            ]:
                                if imp_fld in imp and imp[imp_fld] is not None:
                                    imp[imp_fld] = str(imp[imp_fld])

            medio_pago = doc.get("MedioPago")
            if medio_pago is None or (
                isinstance(medio_pago, list) and len(medio_pago) == 0
            ):
                doc["MedioPago"] = [{"TipoMedioPago": "01", "TotalMedioPago": "0"}]
            elif isinstance(medio_pago, list):
                for mp in medio_pago:
                    if not isinstance(mp, dict):
                        continue
                    if "TipoMedioPago" in mp and mp["TipoMedioPago"] is not None:
                        mp["TipoMedioPago"] = str(mp["TipoMedioPago"])
                    if "TotalMedioPago" in mp and mp["TotalMedioPago"] is not None:
                        mp["TotalMedioPago"] = str(mp["TotalMedioPago"])

        return normalized

    async def get_document(
        self, data: Union[EmitirFacturaRequest, dict], force_refresh: bool = False
    ):
        """
        Consulta el estado de un documento.
        Recibe EL MISMO cuerpo que send_document (EmitirFacturaRequest).
        Envía el payload COMPLETO en el body, y extrae Clave/Consecutivo solo para los Headers.

        Si force_refresh=True, ignora el cache y consulta directamente a Azure.
        """
        payload_dict = {}

        # 1. Normalizar entrada (Dict u Objeto)
        if isinstance(data, EmitirFacturaRequest):
            payload_dict = data.model_dump()
        elif isinstance(data, dict):
            payload_dict = data
        else:
            return {
                "result": False,
                "response": "Formato de datos no válido para consulta.",
            }

        try:
            payload_dict = self._normalize_document_payload(payload_dict)
        except Exception as e:
            return {
                "result": False,
                "response": f"Error normalizando payload para consulta: {str(e)}",
            }

        # 2. Extraer Clave y Consecutivo del Payload Completo
        # Navegamos: DocElectronicos -> [0] -> Encabezado
        try:
            docs = payload_dict.get("DocElectronicos", [])
            if not docs:
                return {
                    "result": False,
                    "response": "El payload no tiene DocElectronicos",
                }

            encabezado = docs[0].get("Encabezado", {})

            consecutive = encabezado.get("NumeroConsecutivo", "").strip()
            clave = encabezado.get("Clave", "").strip()

            # Si están vacíos, buscar en MongoDB
            if not consecutive or not clave:
                codigo_cliente = payload_dict.get("CodigoCliente", "")

                # Buscar el documento emitido más reciente en MongoDB
                invoices_emited = self.mongo_db.get_collection("facturasemitidas")

                # Buscar por CodigoCliente, ordernar por timestamp descendente
                last_invoice = await invoices_emited.find_one(
                    {"original_request.CodigoCliente": codigo_cliente},
                    sort=[("timestamp", -1)],
                )

                if last_invoice and last_invoice.get("response"):
                    consecutive = (
                        last_invoice["response"].get("NumeroConsecutivo", "").strip()
                    )
                    clave = last_invoice["response"].get("Clave", "").strip()

                    # Inyectar en el payload
                    if consecutive and clave:
                        encabezado["NumeroConsecutivo"] = consecutive
                        encabezado["Clave"] = clave
                        logger.info(
                            f"Inyectados de BD - Consecutivo: {consecutive}, Clave: {clave[:20]}..."
                        )

            # Validación final: Para consultar, estos campos NO pueden estar vacíos
            if not consecutive or not clave:
                return {
                    "result": False,
                    "response": "No se encontraron 'NumeroConsecutivo' y 'Clave'. Asegúrate de que el documento fue emitido previamente con /send/document",
                }

        except Exception as e:
            logger.exception(f"Error leyendo estructura del payload: {str(e)}")
            return {
                "result": False,
                "response": f"Error leyendo estructura del payload: {str(e)}",
            }

        # 3. Preparar Headers (Requeridos por Azure para enrutar la consulta)
        headers_consulta = {
            "NumeroConsecutivo": str(consecutive).strip(),
            "Clave": str(clave).strip(),
        }

        # 3.5 CACHE: Verificar si tenemos respuesta en cache (a menos que force_refresh sea True)
        codigo_cliente = payload_dict.get("CodigoCliente", "")
        cache_key = self._get_cache_key(codigo_cliente, consecutive, clave)

        if not force_refresh:
            cached_response = self._get_cached_response(cache_key)

            if cached_response:
                return {"result": True, "response": cached_response}
        else:
            logger.info(f"FORCE_REFRESH activado - ignorando cache para {cache_key}")

        # 4. Enviar Petición (sin cache)
        # PATH: ConsultaDocumento
        # HEADERS: Consecutivo + Clave
        # BODY: El Payload COMPLETO (payload_dict)
        result = await self._request_external(
            path="ConsultaDocumento",
            additional_headers=headers_consulta,
            payload=payload_dict,
        )

        # 5. Guardar en cache si fue exitoso
        if result.get("result") and result.get("response"):
            self._set_cache(cache_key, result["response"])

            try:
                # Determine if this is an ND (Nota de Débito, type 03) or regular invoice
                tipo_documento = None
                docs = payload_dict.get("DocElectronicos", [])
                if docs:
                    tipo_documento = docs[0].get("Encabezado", {}).get("TipoDocumento", "").strip()

                # Update the invoice in MongoDB
                invoices_emited = self.mongo_db.get_collection("facturasemitidas")
                
                # CORRECCIÓN: No sobrescribir Clave y NumeroConsecutivo si ya existen
                # Usar $set con campos específicos en lugar de sobrescribir todo response
                update_data = {"updated_at": datetime.now()}
                
                # Solo actualizar campos que no sean Clave y NumeroConsecutivo
                # para evitar perder estos valores si Hacienda no los devuelve
                for key, value in result["response"].items():
                    if key not in ["Clave", "NumeroConsecutivo"]:
                        update_data[f"response.{key}"] = value
                
                # Actualizar Clave y NumeroConsecutivo solo si vienen en la respuesta
                if "Clave" in result["response"] and result["response"]["Clave"]:
                    update_data["response.Clave"] = result["response"]["Clave"]
                if "NumeroConsecutivo" in result["response"] and result["response"]["NumeroConsecutivo"]:
                    update_data["response.NumeroConsecutivo"] = result["response"]["NumeroConsecutivo"]
                
                await invoices_emited.update_many(
                    {"response.Clave": clave},
                    {"$set": update_data}
                )
                logger.info(f"Base de datos actualizada con estado de la factura {clave}")

                # If this is an ND (tipo 03), also update invoicecorrections with respuestaHaciendaND
                if tipo_documento == "03":
                    invoice_corrections = self.mongo_db.get_collection("invoicecorrections")
                    
                    # Get the ND record to find the original factura
                    nd_record = await invoice_corrections.find_one({"notaDebitoClave": clave})
                    logger.info(f"[DEBUG ND] Buscando ND con Clave {clave}, encontrado: {nd_record is not None}")
                    
                    # Start with the response from Hacienda
                    respuesta_completa = dict(result["response"])
                    logger.info(f"[DEBUG ND] Respuesta inicial desde Hacienda: {list(respuesta_completa.keys())}")
                    
                    # If we have the original factura reference, get its XML fields
                    if nd_record and nd_record.get("facturaOriginalId"):
                        logger.info(f"[DEBUG ND] FacturaOriginalId: {nd_record.get('facturaOriginalId')}")
                        invoices_emited_coll = self.mongo_db.get_collection("facturasemitidas")
                        try:
                            original_factura = await invoices_emited_coll.find_one(
                                {"_id": ObjectId(str(nd_record["facturaOriginalId"]))}
                            )
                            logger.info(f"[DEBUG ND] Factura original encontrada: {original_factura is not None}")
                            if original_factura and original_factura.get("response"):
                                # Add XMLFirmado and XMLRespuesta from original factura
                                original_response = original_factura["response"]
                                logger.info(f"[DEBUG ND] Campos en respuesta original: {list(original_response.keys())}")
                                if original_response.get("XMLFirmado"):
                                    respuesta_completa["XMLFirmado"] = original_response["XMLFirmado"]
                                    logger.info(f"[DEBUG ND] ✓ XMLFirmado agregado (longitud: {len(original_response['XMLFirmado'])})")
                                if original_response.get("XMLRespuesta"):
                                    respuesta_completa["XMLRespuesta"] = original_response["XMLRespuesta"]
                                    logger.info(f"[DEBUG ND] ✓ XMLRespuesta agregado (longitud: {len(original_response['XMLRespuesta'])})")
                        except Exception as e:
                            logger.warning(f"[DEBUG ND] Error obteniendo XML fields: {e}")
                    else:
                        logger.warning(f"[DEBUG ND] No hay ND record o no tiene facturaOriginalId")
                    
                    logger.info(f"[DEBUG ND] Respuesta final a guardar: {list(respuesta_completa.keys())}")
                    
                    await invoice_corrections.update_many(
                        {"notaDebitoClave": clave},
                        {"$set": {
                            "respuestaHaciendaND": respuesta_completa,
                            "updated_at": datetime.now()
                        }}
                    )
                    logger.info(f"Base de datos actualizada con estado de Nota de Débito {clave}")

            except Exception as e:
                logger.error(f"Error actualizando estado en BD: {e}")

        return result

    async def send_document(self, data: Union[EmitirFacturaRequest, dict]):
        """
        Emite una factura nueva.
        Normaliza payload ANTES de validar, luego envía a Azure.
        """
        logger.info("Iniciando emisión de documento...")

        # 1. Normalizar entrada primero (antes de validar con Pydantic)
        payload_dict = {}

        if isinstance(data, EmitirFacturaRequest):
            payload_dict = data.model_dump()
        elif isinstance(data, dict):
            payload_dict = data.copy()
        else:
            return {"result": False, "response": f"Tipo no soportado: {type(data)}"}

        try:
            payload_dict = self._normalize_document_payload(payload_dict)
        except Exception as e:
            return {
                "result": False,
                "response": f"Error normalizando payload para emisión: {str(e)}",
            }

        # 2. Validar después de normalizar
        try:
            req = EmitirFacturaRequest.model_validate(payload_dict)
        except ValidationError as err:
            return {"result": False, "response": f"Error validando modelo: {err}"}

        # 3. Enviar a Azure
        result = await self._request_external(
            path="RegistraDocumento44", payload=payload_dict
        )

        # 4. Guardar Bitácora y contexto de origen
        invoices_emited = self.mongo_db.get_collection("facturasemitidas")

        contexto = {
            "tipo": (
                payload_dict.get("contexto", {}).get("tipo")
                if isinstance(payload_dict.get("contexto"), dict)
                else payload_dict.get("tipoContexto")
                or payload_dict.get("ContextoTipo")
            ),
            "idContexto": (
                payload_dict.get("contexto", {}).get("idContexto")
                if isinstance(payload_dict.get("contexto"), dict)
                else payload_dict.get("idContexto")
            ),
            "reservaId": (
                payload_dict.get("contexto", {}).get("reservaId")
                if isinstance(payload_dict.get("contexto"), dict)
                else payload_dict.get("reservaId")
            ),
            "origen": (
                payload_dict.get("contexto", {}).get("origen")
                if isinstance(payload_dict.get("contexto"), dict)
                else payload_dict.get("origen")
            ),
        }

        await invoices_emited.insert_one(
            {
                **result,
                "data": payload_dict,
                "contexto": contexto,
                "original_request": req.model_dump(),
                "timestamp": datetime.now(),
            }
        )

        # 5. Actualizar estado de la reserva a "Pagada" después de intentar emisión
        # Se hace INDEPENDIENTEMENTE del resultado, ya que la reserva debe marcarse como pagada
        # si el cliente emitió una factura (aunque haya error después)
        logger.info(
            f"After emission - result.result: {result.get('result')}, contexto.reservaId: {contexto.get('reservaId')}"
        )

        if contexto.get("reservaId"):
            logger.info(f"Tiene reservaId, intentando marcar como pagada...")
            try:
                from bson import ObjectId

                reservas = self.mongo_db.get_collection("reservas")
                reserva_id = contexto["reservaId"]

                # Validar que sea un ObjectId válido
                try:
                    obj_id = ObjectId(reserva_id)
                except:
                    obj_id = reserva_id

                logger.info(f"Looking for reservation with ID: {obj_id}")
                update_result = await reservas.update_one(
                    {"_id": obj_id}, {"$set": {"estado": "Pagada"}}
                )
                logger.info(
                    f"Update result - matched: {update_result.matched_count}, modified: {update_result.modified_count}"
                )
                if update_result.matched_count == 0:
                    logger.warning(f"No se encontró reserva con ID {reserva_id}")
                elif update_result.modified_count > 0:
                    logger.info(f"Reserva {reserva_id} actualizada a estado 'Pagada'")
                else:
                    logger.info(f"Reserva {reserva_id} ya tenía estado 'Pagada'")
            except Exception as e:
                logger.error(
                    f"Error actualizando estado de reserva: {str(e)}", exc_info=True
                )
        else:
            logger.warning(f"No hay reservaId en contexto, no se actualizará estado")

        return result


fe_api = APIConsumer()
