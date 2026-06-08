# FARO Electronic Invoice Integration

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-green.svg)](https://www.mongodb.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

> API de integración para la emisión y consulta de facturas electrónicas de Costa Rica (Ministerio de Hacienda).

## 📋 Descripción

Servicio de integración con el sistema de facturación electrónica de Costa Rica. Permite el registro y consulta de documentos electrónicos (facturas y tiquetes) cumpliendo con los requerimientos del Ministerio de Hacienda.

### Características

- ✅ Envío de facturas electrónicas (FE)
- ✅ Envío de tiquetes electrónicos (TE)
- ✅ Consulta de documentos procesados
- ✅ Validación automática de parámetros fiscales
- ✅ Integración con MongoDB para persistencia
- ✅ API REST con documentación automática (Swagger/ReDoc)
- ✅ Validación de datos con Pydantic
- ✅ Operaciones asíncronas con Motor y httpx

## 🚀 Inicio Rápido

### Requisitos Previos

- Python 3.11 o superior
- MongoDB Atlas o MongoDB local
- Credenciales de API de facturación electrónica CR

### Instalación

1. **Clonar el repositorio**
```bash
git clone https://github.com/Kervin5705/faro-electronic-invoice-integration.git
cd faro-electronic-invoice-integration
```

2. **Instalar uv (gestor de paquetes)**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

3. **Instalar dependencias**
```bash
uv sync
```

4. **Configurar variables de entorno**
```bash
cp .env.example .env
```

Edita el archivo `.env` con tus credenciales:
```env
FE_API_ENDPOINT=https://apifecr-01-68su.azurewebsites.net/
USER=tu_usuario
USER_PASSWORD=tu_password
CLIENT_CODE=tu_codigo_cliente
MONGO_URI=mongodb+srv://user:pass@cluster.mongodb.net/
```

### Ejecución

**Modo desarrollo:**
```bash
uv run fastapi dev
```

**Modo producción:**
```bash
uv run fastapi run
```

La API estará disponible en:
- **API**: http://localhost:8000
- **Docs (Swagger)**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📚 Documentación de API

### Endpoints Principales

#### `GET /test`
Health check del servicio.

```bash
curl http://localhost:8000/test
```

#### `POST /get/document`
Consulta un documento electrónico previamente enviado.

```json
{
  "document_num_consecutive": "00100001010000000123",
  "document_pass": "50610122500310165857"
}
```

#### `POST /send/document`
Envía un documento electrónico (factura o tiquete) a Hacienda.

```json
{
  "receiver_id_num": "115600784023",
  "document_type": "1",
  "sale_condition": "1",
  "payment_method": "01",
  "currency_type": "1",
  "codigo_actividad": "642005",
  "items": [
    {
      "codigoCabys": "8419000000000",
      "cantidadArticulo": 2,
      "nombre": "Producto ejemplo",
      "precioCompra": 1500.00
    }
  ]
}
```

## 🏗️ Estructura del Proyecto

```
faro-electronic-invoice-integration/
├── app/
│   ├── main.py              # Punto de entrada FastAPI
│   └── src/
│       ├── api.py           # Lógica de negocio
│       ├── config.py        # Configuración con Pydantic
│       └── models.py        # Modelos de datos
├── docs/
│   ├── fe.json             # Ejemplo factura electrónica
│   └── te.json             # Ejemplo tiquete electrónico
├── pyproject.toml          # Dependencias del proyecto
├── Dockerfile              # Imagen Docker
└── README.md
```

## 🔧 Tecnologías

- **[FastAPI](https://fastapi.tiangolo.com/)** - Framework web asíncrono
- **[Pydantic](https://docs.pydantic.dev/)** - Validación de datos
- **[Motor](https://motor.readthedocs.io/)** - Driver async de MongoDB
- **[httpx](https://www.python-httpx.org/)** - Cliente HTTP asíncrono
- **[MongoDB](https://www.mongodb.com/)** - Base de datos NoSQL

## 🐳 Docker

```bash
# Construir imagen
docker build -t faro-einvoice .

# Ejecutar contenedor
docker run -p 8000:8000 --env-file .env faro-einvoice
```

## 🤝 Contribución

1. Fork el proyecto
2. Crea una rama feature (`git checkout -b feature/nueva-funcionalidad`)
3. Commit tus cambios (`git commit -m 'Agregar nueva funcionalidad'`)
4. Push a la rama (`git push origin feature/nueva-funcionalidad`)
5. Abre un Pull Request

## 📝 Licencia

Este proyecto está bajo la Licencia MIT. Ver el archivo [LICENSE](LICENSE) para más detalles.

## 👥 Autores

- **arayaroma** - [arayaroma](https://github.com/arayaroma)
- **Kervin** - [Kervin5705](https://github.com/Kervin5705)

---

**FARO** - Sistema de Gestión Hotelera © 2026
