# Order Fulfillment API

## Project Introduction

This project is an order fulfillment management system based on FastAPI, providing features such as order querying, return processing, and logistics label downloading. The project integrates the DHL logistics interface and the Lingxing e-commerce platform API, supporting batch operations and asynchronous task processing.

## Main Features

### 1. Order Management
- **Order Query**: Supports filtering and querying order lists based on multiple conditions
- **Order Sync**: Automatically synchronizes order data from the last 30 days

### 2. Return Processing
- **Create Return Shipment**: Supports creating single and bulk DHL return shipments
- **Download Return Labels**: Supports downloading single and bulk return shipping labels
- **Return Status Tracking**: Query return shipment status and logistics information

### 3. System Management
- **User Authentication**: JWT Token login and refresh mechanism
- **Access Control**: Role-based access control (RBAC)
- **Menu Management**: Dynamically generate user-accessible menu lists
- **User Management**: System user information querying and password updates

## Technology Stack

- **Backend Framework**: FastAPI + Pydantic
- **Async Support**: asyncio + asyncpg
- **Database**: PostgreSQL (asyncpg asynchronous driver)
- **Authentication**: JWT (Python-JWT)
- **Task Scheduling**: APScheduler
- **HTTP Client**: httpx (asynchronous)
- **Logging**: logging

## Project Structure

```
├── main.py                    # Application Entry Point
├── core/                      # Core Modules
│   ├── config.py             # Configuration Management (Settings)
│   ├── db_client.py          # Database Connection Management
│   ├── http_client.py        # HTTP Client Encapsulation
│   ├── logger.py             # Logging Configuration
│   ├── rate_limit.py         # Rate Limiting Decorator
│   ├── security.py           # JWT Authentication and Permissions
│   ├── token_store.py        # Token Storage Management
│   ├── worker_loop.py        # Async Worker Loop
│   └── download_zip.py       # ZIP File Generation
├── SDK/                       # Third-party SDK
│   ├── dhl_sdk.py           # DHL API SDK
│   └── lx_sdk.py            # Lingxing API SDK
├── clients/                   # Business Clients
│   ├── dhl.py               # DHL Return Processing
│   ├── dhl_base_id.py       # DHL Base Data Query
│   ├── dhl_db.py            # DHL Order Database Operations
│   ├── lx_db.py             # Lingxing Order Database Operations
│   └── user_db.py           # User Database Operations
├── models/                    # Data Models
│   ├── exc_handler.py       # Exception Handling
│   ├── menus.py             # Menu Model
│   ├── order.py             # Order Model
│   ├── return_labels.py     # Return Label Model
│   └── systems.py           # System User Model
├── routers/                   # API Routes
│   ├── auth.py              # Authentication Interface
│   ├── orders.py            # Order Interface
│   ├── returns_labels.py    # Return Label Interface
│   ├── system_user.py       # System User Interface
│   └── systems.py           # System Menu Interface
├── services/                  # Business Services
│   ├── order_sync.py        # Order Sync Service
│   ├── return_download.py   # Return Label Download Service
│   └── return_shipment.py   # Return Shipment Creation Service
├── system/                    # System Functions
│   ├── system_menus.py      # Menu Tree Construction
│   └── system_user.py       # System User Management
├── tasks/                     # Scheduled Tasks
│   └── scheduler.py         # Task Scheduler
└── requirements.txt          # Dependencies List
```

## API Interfaces

### Authentication Module
| Endpoint | Method | Description |
|------|------|------|
| `/auth/login` | POST | User Login |
| `/auth/refresh` | POST | Refresh Token |

### Order Module
| Endpoint | Method | Description | Permission |
|------|------|------|------|
| `/orders/list` | POST | Query Order List | `order:view` |

### Return Label Module
| Endpoint | Method | Description | Permission |
|------|------|------|------|
| `/{order_id}/return` | POST | Create Single Return Shipment | `return:create` |
| `/orders/batch` | POST | Batch Create Return Shipments | `return:create` |
| `/{order_id}/download` | POST | Download Return Shipment | `qr:download` |
| `/download/batch` | POST | Batch Download Return Shipments | `qr:download` |

### System User Module
| Endpoint | Method | Description | Permission |
|------|------|------|------|
| `/system/user` | GET | Get User Info | `system:setting` |
| `/system/user/update` | POST | Update User Password | `system:setting` |
| `/system/user/list` | POST | Get User List | `system:admin` |
| `/systems/list` | GET | Get Menu List | - |

## Installation & Deployment

### Environment Requirements

- Python 3.8+
- PostgreSQL 12+
- Dependencies: `pip install -r requirements.txt`

### Configuration

The project uses Pydantic Settings for configuration management. Key configuration items include:

```python
# Core Configuration (core/config.py)
class Settings(BaseSettings):
    # Database Configuration
    DATABASE_URL: str = "postgresql://user:pass@localhost/db"
    
    # JWT Configuration
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # DHL API Configuration
    DHL_API_KEY: str
    DHL_API_SECRET: str
    DHL_BASE_URL: str = "https://api.dhl.com"
    
    # Lingxing API Configuration
    LX_APP_ID: str
    LX_APP_SECRET: str
    LX_BASE_URL: str = "https://openapi.lingxing.com"
```

### Start Service

```bash
# Start service (default port 8000)
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## Core Functionality Description

### 1. Rate Limiting

The project implements a token bucket-based rate limiting mechanism:

```python
@rate_limit_wait(rate, capacity, key)
```

Parameter Description:
- `rate`: Rate (per second)
- `capacity`: Bucket Capacity
- `key`: Limit Group Identifier

### 2. Token Management

Use the `TokenStore` class to centrally manage Access Tokens for various platforms:

```python
# Get Token
token_data = token_store.get("dhl")

# Set Token
token_store.set("dhl", access_token="xxx", expires_at=1234567890)

# Check Expiration (Default 300 second buffer)
is_expired = token_store.is_expired("dhl")
```

### 3. Asynchronous Task Scheduling

Use `WorkerLoop` to manage the lifecycle of asynchronous tasks:

```python
worker = WorkerLoop()
worker.start()
worker.submit(async_function())
worker.stop()
```

### 4. Scheduled Tasks

Supports scheduled task configuration with Cron expressions:

```python
scheduler = CronScheduler()  # Defaults to Asia/Shanghai timezone
scheduler.add("0 2 * * *", sync_orders)  # Execute daily at 2 AM
scheduler.start()
```

## License

This project follows the license agreement specified in the project repository.