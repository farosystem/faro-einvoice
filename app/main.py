import sys, os, logging, time

from contextlib import asynccontextmanager
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, Body, Query
from fastapi.middleware.cors import CORSMiddleware

from .src.api import fe_api


sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializar y limpiar recursos"""
    yield

    fe_api.mongo_client.close()


app = FastAPI(
    title="FARO Electronic Invoice Integration", version="1.0.0", lifespan=lifespan
)

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://faro.arayaroma.tech",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def test():
    """Health check endpoint"""
    return {
        "version": "1.0.0",
        "name": "FARO-EINVOICE-SERVICE",
        "status": "healthy",
    }


@app.post("/get/document")
async def get_document(request: Dict[str, Any] = Body(...), force_refresh: bool = Query(False)):
    """Consulta un documento electrónico
    Recibe payload con tipos mixtos (int/string) y normaliza antes de validar
    
    Parámetros:
    - force_refresh: Si es True, ignora el cache y consulta directamente a Azure
    """
    result = await fe_api.get_document(request, force_refresh=force_refresh)

    if not result["result"]:
        raise HTTPException(status_code=400, detail=result["response"])

    return result


@app.post("/send/document")
async def send_document(request: Dict[str, Any] = Body(...)):
    """Emite un documento electrónico
    Recibe payload con tipos mixtos (int/string) y normaliza antes de validar
    """
    result = await fe_api.send_document(request)

    if result is None:
        raise HTTPException(
            status_code=500, detail="El servicio de facturación no respondió"
        )

    if not result.get("result"):
        raise HTTPException(status_code=400, detail=result.get("response"))

    return result

@app.get("/cache/status")
async def cache_status():
    """Obtiene estadísticas del cache de consultas a Hacienda"""
    cache_size = len(fe_api.hacienda_cache)
    cache_entries = []
    
    for key, data in fe_api.hacienda_cache.items():
        age_seconds = time.time() - data["timestamp"]
        expires_in = fe_api.cache_ttl_seconds - age_seconds
        cache_entries.append({
            "key": key,
            "age_seconds": round(age_seconds, 2),
            "expires_in_seconds": round(expires_in, 2),
            "estado": data["response"].get("DescripcionEstado", "N/A") if isinstance(data["response"], dict) else "N/A"
        })
    
    return {
        "cache_size": cache_size,
        "cache_ttl_seconds": fe_api.cache_ttl_seconds,
        "entries": cache_entries
    }


@app.delete("/cache/clear")
async def cache_clear(cliente: str = Query(None)):
    """Limpia el cache (opcionalmente para un cliente específico)"""
    if cliente:
        fe_api._clear_cache_for_client(cliente)
        return {"message": f"Cache limpiada para cliente {cliente}"}
    else:
        initial_size = len(fe_api.hacienda_cache)
        fe_api.hacienda_cache.clear()
        return {"message": f"Cache limpiada completamente", "entries_cleared": initial_size}