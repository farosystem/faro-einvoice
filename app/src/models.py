from __future__ import annotations
from typing import List, Optional, Any, Union
from pydantic import BaseModel


class Exoneracion(BaseModel):
    TipoDocumento: Optional[str] = None
    NumeroDocumento: Optional[str] = None
    NombreInstitucion: Optional[str] = None
    PorcentajeExoneracion: Optional[float] = None
    MontoExoneracion: Optional[float] = None


class ImpuestoDetalle(BaseModel):
    Codigo: Union[str, int]
    CodigoTarifa: Union[str, int]
    Tarifa: Union[str, int]
    FactorIVA: Union[str, int]
    MontoExportacion: Union[str, int]
    Exoneracion: Optional["Exoneracion"] = None


class LineaDetalle(BaseModel):
    EsServicio: Any
    CodigoCabys: Union[str, int]
    CodigoTipo: Union[str, List[Union[str, int]]]
    Codigo: Union[str, List[Union[str, int]]]
    PartidaArancelaria: Optional[str] = ""
    Cantidad: Any
    UnidadMedida: Union[str, int]
    UnidadMedidaComercial: Optional[str] = ""
    Detalle: str
    PrecioUnitario: Any
    DescripcionExtra: Optional[str] = ""
    BaseImponible: float
    DescuentoMonto: Union[str, float, int] = 0
    DescuentoDetalle: Optional[str] = ""
    DescuentoCodigo: Optional[str] = ""
    Impuestos: List[ImpuestoDetalle]


class MedioPago(BaseModel):
    TipoMedioPago: Union[str, int]
    TotalMedioPago: Union[str, int, float]


class ReceptorModel(BaseModel):
    Nombre: Optional[str] = None
    IdentificacionTipo: Optional[str] = None
    IdentificacionNumero: Optional[str] = None
    NombreComercial: Optional[str] = None
    CorreoElectronico: Optional[str] = None
    CorreoElectronicoCC: Optional[str] = None
    ActividadEconomica: Optional[str] = None


class Encabezado(BaseModel):
    TipoDocumento: Union[str, int]
    SecuenciaControlada: Union[str, int] = 0
    NumeroConsecutivo: Optional[str] = ""
    Clave: Optional[str] = ""
    SecuenciaDocumento: Union[str, int] = 0
    Sucursal: Union[str, int, None] = ""
    Terminal: Union[str, int, None] = ""
    SituacionEnvio: Union[str, int] = 0
    CodigoActividad: Optional[str] = ""
    FechaEmision: Optional[str] = None
    CondicionVenta: Union[str, int]
    PlazoCredito: Union[str, int, None] = ""
    TipoCambio: Union[str, float] = 1
    CodigoMoneda: str
    Receptor: Optional[ReceptorModel] = None


class DocElectronico(BaseModel):
    Encabezado: Encabezado
    LineasDetalle: List[LineaDetalle]
    MedioPago: List[MedioPago]
    InformacionReferencia: Optional[dict] = None


class ContextoDocumento(BaseModel):
    tipo: Optional[str] = None
    idContexto: Optional[str] = None
    reservaId: Optional[str] = None
    origen: Optional[str] = None


class EmitirFacturaRequest(BaseModel):
    CodigoCliente: str
    DocElectronicos: List[DocElectronico]
    contexto: Optional[ContextoDocumento] = None
    idContexto: Optional[str] = None
    reservaId: Optional[str] = None
    tipoContexto: Optional[str] = None
    origen: Optional[str] = None
