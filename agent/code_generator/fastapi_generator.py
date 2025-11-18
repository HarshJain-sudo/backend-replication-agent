"""
FastAPI Code Generator

Generates complete FastAPI backend including routers, schemas,
models, services, and validations.
"""

import os
from typing import Dict, List, Any, Optional
from pathlib import Path
from loguru import logger

from agent.api_inference import InferredAPI, EndpointSpec, FieldSchema
from agent.schema_inference import InferredDatabaseSchema
from agent.business_logic_detector import (
    DetectedBusinessLogic,
    ValidationRule
)


class FastAPIGenerator:
    """
    Generates complete FastAPI backend code
    """

    def __init__(self, output_dir: str = "generated_backend"):
        """
        Initialize FastAPI generator
        
        Args:
            output_dir: Output directory for generated code
        """
        self.output_dir = Path(output_dir)
        self.app_dir = self.output_dir / "app"

    def generate_backend(
        self,
        inferred_api: InferredAPI,
        db_schema: InferredDatabaseSchema,
        business_logic: DetectedBusinessLogic
    ) -> None:
        """
        Generate complete FastAPI backend
        
        Args:
            inferred_api: Inferred API structure
            db_schema: Database schema
            business_logic: Detected business logic
        """
        logger.info("Generating FastAPI backend...")
        
        # Create directory structure
        self._create_directory_structure()
        
        # Generate main.py
        self._generate_main_file(inferred_api)
        
        # Generate database setup
        self._generate_database_module()
        
        # Generate models
        self._generate_models(db_schema)
        
        # Generate schemas (Pydantic)
        self._generate_schemas(inferred_api, business_logic)
        
        # Generate routers
        self._generate_routers(inferred_api, business_logic)
        
        # Generate services
        self._generate_services(db_schema)
        
        # Generate validations
        self._generate_validations(business_logic)
        
        # Generate requirements.txt
        self._generate_requirements()
        
        # Generate config
        self._generate_config()
        
        logger.info(
            f"Backend generated successfully in {self.output_dir}"
        )

    def _create_directory_structure(self) -> None:
        """Create all necessary directories"""
        directories = [
            self.app_dir,
            self.app_dir / "routers",
            self.app_dir / "schemas",
            self.app_dir / "models",
            self.app_dir / "services",
            self.app_dir / "validations",
            self.output_dir / "tests",
            self.output_dir / "migrations",
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            
            # Create __init__.py files
            if 'app' in str(directory):
                (directory / "__init__.py").touch()

    def _generate_main_file(self, inferred_api: InferredAPI) -> None:
        """Generate main.py"""
        # Get unique tags (resources)
        tags = set()
        for endpoint in inferred_api.endpoints.values():
            tags.update(endpoint.tags)
        
        code = f'''"""
Main FastAPI Application

Auto-generated backend replicating target application behavior.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.config import settings

# Import routers
{self._generate_router_imports(tags)}

# Create database tables
Base.metadata.create_all(bind=engine)

# Initialize FastAPI app
app = FastAPI(
    title="Replicated Backend API",
    description="Auto-generated API from HAR analysis",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
{self._generate_router_includes(tags)}

@app.get("/")
async def root():
    """Root endpoint"""
    return {{
        "message": "Replicated Backend API",
        "version": "1.0.0",
        "docs": "/docs"
    }}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {{"status": "healthy"}}
'''
        
        self._write_file(self.app_dir / "main.py", code)

    def _generate_router_imports(self, tags: set) -> str:
        """Generate router import statements"""
        imports = []
        for tag in sorted(tags):
            safe_name = self._to_snake_case(tag)
            imports.append(
                f"from app.routers import {safe_name}_router"
            )
        return "\n".join(imports)

    def _generate_router_includes(self, tags: set) -> str:
        """Generate router include statements"""
        includes = []
        for tag in sorted(tags):
            safe_name = self._to_snake_case(tag)
            includes.append(
                f'app.include_router('
                f'{safe_name}_router.router, '
                f'prefix="/api/{safe_name}", '
                f'tags=["{tag}"])'
            )
        return "\n".join(includes)

    def _generate_database_module(self) -> None:
        """Generate database.py"""
        code = '''"""
Database Configuration

SQLAlchemy setup and session management.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

# Create database engine
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20
)

# Create session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Create base class for models
Base = declarative_base()


def get_db():
    """
    Dependency for getting database session
    
    Yields:
        Database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'''
        
        self._write_file(self.app_dir / "database.py", code)

    def _generate_config(self) -> None:
        """Generate config.py"""
        code = '''"""
Application Configuration

Loads configuration from environment variables.
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings"""
    
    # Database
    DATABASE_URL: str = (
        "postgresql://user:password@localhost:5432/replicated_app"
    )
    
    # Application
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    DEBUG: bool = False
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-this"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:8000"
    
    class Config:
        env_file = ".env"


settings = Settings()
'''
        
        self._write_file(self.app_dir / "config.py", code)

    def _generate_models(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """Generate SQLAlchemy models"""
        for table_name, table in db_schema.tables.items():
            model_code = self._generate_model_code(
                table_name,
                table,
                db_schema
            )
            
            filename = f"{self._to_snake_case(table_name)}.py"
            self._write_file(
                self.app_dir / "models" / filename,
                model_code
            )
        
        # Generate models __init__.py
        self._generate_models_init(db_schema)

    def _generate_model_code(
        self,
        table_name: str,
        table,
        db_schema: InferredDatabaseSchema
    ) -> str:
        """Generate code for a single model"""
        class_name = self._to_pascal_case(table_name)
        
        # Generate imports
        imports = '''"""
{class_name} Model

Auto-generated SQLAlchemy model.
"""

from sqlalchemy import Column, String, Integer, Boolean, DateTime
from sqlalchemy import Text, DECIMAL, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import uuid
'''
        
        # Generate enum definitions if needed
        enum_defs = ""
        for fk in table.foreign_keys:
            pass  # Handle enums
        
        # Generate columns
        columns = []
        for col_name, col in table.columns.items():
            column_def = self._generate_column_definition(col)
            columns.append(f"    {col_name} = {column_def}")
        
        # Generate relationships
        relationships = []
        for fk in table.foreign_keys:
            ref_class = self._to_pascal_case(fk.referenced_table)
            rel_def = (
                f'    {fk.referenced_table.rstrip("s")} = '
                f'relationship("{ref_class}", '
                f'back_populates="{table_name}")'
            )
            relationships.append(rel_def)
        
        code = f'''{imports}

class {class_name}(Base):
    """
    {class_name} model representing {table_name} table
    """
    
    __tablename__ = "{table_name}"
    
    # Columns
{chr(10).join(columns)}
    
    # Relationships
{chr(10).join(relationships) if relationships else "    pass"}
    
    def __repr__(self):
        return f"<{class_name}(id={{self.id}})>"
'''
        
        return code

    def _generate_column_definition(self, col) -> str:
        """Generate SQLAlchemy column definition"""
        parts = []
        
        # Map database type to SQLAlchemy type
        if col.db_type.startswith('VARCHAR'):
            parts.append(f"String({col.max_length or 255})")
        elif col.db_type == 'TEXT':
            parts.append("Text")
        elif col.db_type == 'INTEGER':
            parts.append("Integer")
        elif col.db_type == 'BOOLEAN':
            parts.append("Boolean")
        elif col.db_type == 'TIMESTAMP':
            parts.append("DateTime(timezone=True)")
        elif col.db_type == 'UUID':
            parts.append("UUID(as_uuid=True)")
        elif col.db_type == 'JSONB':
            parts.append("JSONB")
        elif col.db_type == 'DECIMAL':
            parts.append("DECIMAL")
        else:
            parts.append("String")
        
        # Add constraints
        constraints = []
        
        if col.primary_key:
            constraints.append("primary_key=True")
            if col.db_type == 'UUID':
                constraints.append("default=uuid.uuid4")
        
        if col.unique:
            constraints.append("unique=True")
        
        if not col.nullable and not col.primary_key:
            constraints.append("nullable=False")
        
        if col.default and not col.primary_key:
            if col.default == 'CURRENT_TIMESTAMP':
                constraints.append("server_default=func.now()")
            else:
                constraints.append(f"default={repr(col.default)}")
        
        column_def = f"Column({parts[0]}"
        if constraints:
            column_def += f", {', '.join(constraints)}"
        column_def += ")"
        
        return column_def

    def _generate_models_init(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """Generate models/__init__.py"""
        imports = []
        all_models = []
        
        for table_name in db_schema.tables.keys():
            class_name = self._to_pascal_case(table_name)
            module_name = self._to_snake_case(table_name)
            imports.append(
                f"from app.models.{module_name} import {class_name}"
            )
            all_models.append(class_name)
        
        code = f'''"""
Models Package

Auto-generated SQLAlchemy models.
"""

{chr(10).join(imports)}

__all__ = {all_models}
'''
        
        self._write_file(
            self.app_dir / "models" / "__init__.py",
            code
        )

    def _generate_schemas(
        self,
        inferred_api: InferredAPI,
        business_logic: DetectedBusinessLogic
    ) -> None:
        """Generate Pydantic schemas"""
        # Group endpoints by resource
        resources = {}
        for key, endpoint in inferred_api.endpoints.items():
            if endpoint.tags:
                resource = endpoint.tags[0]
                if resource not in resources:
                    resources[resource] = []
                resources[resource].append(endpoint)
        
        # Generate schema for each resource
        for resource, endpoints in resources.items():
            schema_code = self._generate_schema_code(
                resource,
                endpoints,
                business_logic
            )
            
            filename = f"{self._to_snake_case(resource)}.py"
            self._write_file(
                self.app_dir / "schemas" / filename,
                schema_code
            )
        
        # Generate schemas __init__.py
        self._generate_schemas_init(resources.keys())

    def _generate_schema_code(
        self,
        resource: str,
        endpoints: List[EndpointSpec],
        business_logic: DetectedBusinessLogic
    ) -> str:
        """Generate Pydantic schema code for a resource"""
        class_name = self._to_pascal_case(resource.rstrip('s'))
        
        code = f'''"""
{class_name} Schemas

Auto-generated Pydantic schemas for validation.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Any
from datetime import datetime
from uuid import UUID


class {class_name}Base(BaseModel):
    """Base schema with common fields"""
    {self._generate_schema_fields(endpoints, 'base')}


class {class_name}Create(BaseModel):
    """Schema for creating {class_name}"""
    {self._generate_schema_fields(endpoints, 'create')}
    
    {self._generate_validators(resource, business_logic)}


class {class_name}Update(BaseModel):
    """Schema for updating {class_name}"""
    {self._generate_schema_fields(endpoints, 'update')}


class {class_name}Response(BaseModel):
    """Schema for {class_name} response"""
    id: UUID
    {self._generate_schema_fields(endpoints, 'response')}
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class {class_name}List(BaseModel):
    """Schema for list of {class_name}"""
    items: List[{class_name}Response]
    total: int
    page: Optional[int] = None
    limit: Optional[int] = None
'''
        
        return code

    def _generate_schema_fields(
        self,
        endpoints: List[EndpointSpec],
        schema_type: str
    ) -> str:
        """Generate Pydantic field definitions"""
        fields = {}
        
        # Collect fields from endpoints
        for endpoint in endpoints:
            if schema_type in ['create', 'base']:
                if (endpoint.method == 'POST' and 
                    endpoint.request_schema.body):
                    fields.update(endpoint.request_schema.body)
            elif schema_type == 'response':
                if 200 in endpoint.response_schemas:
                    response = endpoint.response_schemas[200]
                    if response.body:
                        fields.update(response.body)
        
        if not fields:
            return "pass"
        
        field_defs = []
        for field_name, field_schema in fields.items():
            if field_name in ['id', 'created_at', 'updated_at']:
                continue
            
            field_def = self._generate_pydantic_field(
                field_name,
                field_schema,
                schema_type
            )
            field_defs.append(field_def)
        
        return "\n    ".join(field_defs) if field_defs else "pass"

    def _generate_pydantic_field(
        self,
        field_name: str,
        field_schema: FieldSchema,
        schema_type: str
    ) -> str:
        """Generate a Pydantic field definition"""
        # Map to Python type
        type_map = {
            'string': 'str',
            'integer': 'int',
            'number': 'float',
            'boolean': 'bool',
            'array': 'List[Any]',
            'object': 'dict',
        }
        
        py_type = type_map.get(field_schema.type, 'str')
        
        # Make optional if not required or nullable
        if (not field_schema.required or field_schema.nullable or 
            schema_type == 'update'):
            py_type = f"Optional[{py_type}]"
        
        # Generate Field() with constraints
        field_args = []
        
        if schema_type == 'update':
            field_args.append("None")
        
        if field_schema.min_length:
            field_args.append(f"min_length={field_schema.min_length}")
        
        if field_schema.max_length:
            field_args.append(f"max_length={field_schema.max_length}")
        
        if field_schema.minimum is not None:
            field_args.append(f"ge={field_schema.minimum}")
        
        if field_schema.maximum is not None:
            field_args.append(f"le={field_schema.maximum}")
        
        if field_args:
            return (
                f"{field_name}: {py_type} = "
                f"Field({', '.join(field_args)})"
            )
        else:
            default = " = None" if 'Optional' in py_type else ""
            return f"{field_name}: {py_type}{default}"

    def _generate_validators(
        self,
        resource: str,
        business_logic: DetectedBusinessLogic
    ) -> str:
        """Generate Pydantic validators"""
        # This is a placeholder for custom validators
        return "pass"

    def _generate_schemas_init(self, resources: set) -> None:
        """Generate schemas/__init__.py"""
        imports = []
        
        for resource in sorted(resources):
            class_name = self._to_pascal_case(resource.rstrip('s'))
            module_name = self._to_snake_case(resource)
            imports.append(
                f"from app.schemas.{module_name} import ("
                f"\n    {class_name}Base,"
                f"\n    {class_name}Create,"
                f"\n    {class_name}Update,"
                f"\n    {class_name}Response,"
                f"\n    {class_name}List"
                f"\n)"
            )
        
        code = f'''"""
Schemas Package

Auto-generated Pydantic schemas.
"""

{chr(10).join(imports)}
'''
        
        self._write_file(
            self.app_dir / "schemas" / "__init__.py",
            code
        )

    def _generate_routers(
        self,
        inferred_api: InferredAPI,
        business_logic: DetectedBusinessLogic
    ) -> None:
        """Generate API routers"""
        # Group endpoints by resource
        resources = {}
        for key, endpoint in inferred_api.endpoints.items():
            if endpoint.tags:
                resource = endpoint.tags[0]
                if resource not in resources:
                    resources[resource] = []
                resources[resource].append(endpoint)
        
        # Generate router for each resource
        for resource, endpoints in resources.items():
            router_code = self._generate_router_code(
                resource,
                endpoints
            )
            
            filename = f"{self._to_snake_case(resource)}_router.py"
            self._write_file(
                self.app_dir / "routers" / filename,
                router_code
            )
        
        # Generate routers __init__.py
        self._generate_routers_init(resources.keys())

    def _generate_router_code(
        self,
        resource: str,
        endpoints: List[EndpointSpec]
    ) -> str:
        """Generate router code for a resource"""
        class_name = self._to_pascal_case(resource.rstrip('s'))
        model_name = self._to_snake_case(resource.rstrip('s'))
        
        # Generate route handlers
        route_handlers = []
        for endpoint in endpoints:
            handler = self._generate_route_handler(
                endpoint,
                class_name,
                model_name
            )
            route_handlers.append(handler)
        
        code = f'''"""
{class_name} Router

Auto-generated API routes for {class_name}.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from app.database import get_db
from app.models.{model_name} import {class_name}
from app.schemas.{model_name} import (
    {class_name}Create,
    {class_name}Update,
    {class_name}Response,
    {class_name}List
)

router = APIRouter()

{chr(10 + 10).join(route_handlers)}
'''
        
        return code

    def _generate_route_handler(
        self,
        endpoint: EndpointSpec,
        class_name: str,
        model_name: str
    ) -> str:
        """Generate a single route handler"""
        method = endpoint.method.lower()
        path = endpoint.path.replace('{id}', '{item_id}')
        
        # Remove base path if present
        if '/api/' in path:
            path = path.split('/api/', 1)[1]
        if path.startswith(f'/{model_name}s'):
            path = path.replace(f'/{model_name}s', '', 1)
        if not path:
            path = '/'
        
        if method == 'get' and '{item_id}' not in path:
            # List endpoint
            return self._generate_list_handler(
                class_name,
                model_name,
                path
            )
        elif method == 'get' and '{item_id}' in path:
            # Get single item
            return self._generate_get_handler(
                class_name,
                model_name,
                path
            )
        elif method == 'post':
            return self._generate_create_handler(
                class_name,
                model_name,
                path
            )
        elif method == 'put' or method == 'patch':
            return self._generate_update_handler(
                class_name,
                model_name,
                path
            )
        elif method == 'delete':
            return self._generate_delete_handler(
                class_name,
                model_name,
                path
            )
        
        return ""

    def _generate_list_handler(
        self,
        class_name: str,
        model_name: str,
        path: str
    ) -> str:
        """Generate list/search handler"""
        return f'''
@router.get(
    "{path}",
    response_model={class_name}List
)
async def list_{model_name}s(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    List all {model_name}s with pagination
    """
    items = db.query({class_name}).offset(skip).limit(limit).all()
    total = db.query({class_name}).count()
    
    return {{
        "items": items,
        "total": total,
        "page": skip // limit + 1,
        "limit": limit
    }}
'''

    def _generate_get_handler(
        self,
        class_name: str,
        model_name: str,
        path: str
    ) -> str:
        """Generate get single item handler"""
        return f'''
@router.get(
    "{path}",
    response_model={class_name}Response
)
async def get_{model_name}(
    item_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get a single {model_name} by ID
    """
    item = db.query({class_name}).filter(
        {class_name}.id == item_id
    ).first()
    
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{class_name} not found"
        )
    
    return item
'''

    def _generate_create_handler(
        self,
        class_name: str,
        model_name: str,
        path: str
    ) -> str:
        """Generate create handler"""
        return f'''
@router.post(
    "{path}",
    response_model={class_name}Response,
    status_code=status.HTTP_201_CREATED
)
async def create_{model_name}(
    item_data: {class_name}Create,
    db: Session = Depends(get_db)
):
    """
    Create a new {model_name}
    """
    item = {class_name}(**item_data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    
    return item
'''

    def _generate_update_handler(
        self,
        class_name: str,
        model_name: str,
        path: str
    ) -> str:
        """Generate update handler"""
        return f'''
@router.put(
    "{path}",
    response_model={class_name}Response
)
async def update_{model_name}(
    item_id: UUID,
    item_data: {class_name}Update,
    db: Session = Depends(get_db)
):
    """
    Update a {model_name}
    """
    item = db.query({class_name}).filter(
        {class_name}.id == item_id
    ).first()
    
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{class_name} not found"
        )
    
    for key, value in item_data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    
    db.commit()
    db.refresh(item)
    
    return item
'''

    def _generate_delete_handler(
        self,
        class_name: str,
        model_name: str,
        path: str
    ) -> str:
        """Generate delete handler"""
        return f'''
@router.delete(
    "{path}",
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_{model_name}(
    item_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Delete a {model_name}
    """
    item = db.query({class_name}).filter(
        {class_name}.id == item_id
    ).first()
    
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{class_name} not found"
        )
    
    db.delete(item)
    db.commit()
    
    return None
'''

    def _generate_routers_init(self, resources: set) -> None:
        """Generate routers/__init__.py"""
        imports = []
        
        for resource in sorted(resources):
            module_name = self._to_snake_case(resource)
            imports.append(
                f"from app.routers import {module_name}_router"
            )
        
        code = f'''"""
Routers Package

Auto-generated API routers.
"""

{chr(10).join(imports)}
'''
        
        self._write_file(
            self.app_dir / "routers" / "__init__.py",
            code
        )

    def _generate_services(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """Generate service layer (placeholder)"""
        code = '''"""
Services Package

Business logic and service layer.
"""

# Services can be added here for complex business logic
'''
        
        self._write_file(
            self.app_dir / "services" / "__init__.py",
            code
        )

    def _generate_validations(
        self,
        business_logic: DetectedBusinessLogic
    ) -> None:
        """Generate validation utilities"""
        code = '''"""
Validations Package

Custom validation utilities and rules.
"""

from typing import Any


def validate_email(email: str) -> bool:
    """Validate email format"""
    import re
    pattern = r'^[\\w\\.-]+@[\\w\\.-]+\\.\\w+$'
    return re.match(pattern, email) is not None


def validate_uuid(value: str) -> bool:
    """Validate UUID format"""
    import re
    pattern = (
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-'
        r'[0-9a-f]{4}-[0-9a-f]{12}$'
    )
    return re.match(pattern, value, re.IGNORECASE) is not None
'''
        
        self._write_file(
            self.app_dir / "validations" / "__init__.py",
            code
        )

    def _generate_requirements(self) -> None:
        """Generate requirements.txt for generated backend"""
        requirements = '''# Generated Backend Requirements

# Core
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
pydantic-settings==2.1.0

# Database
sqlalchemy==2.0.25
psycopg2-binary==2.9.9
alembic==1.13.1

# Utilities
python-dotenv==1.0.0
python-multipart==0.0.6

# Testing
pytest==7.4.4
pytest-asyncio==0.23.3
httpx==0.26.0
'''
        
        self._write_file(self.output_dir / "requirements.txt", requirements)

    def _to_snake_case(self, text: str) -> str:
        """Convert text to snake_case"""
        import re
        text = re.sub(r'(?<!^)(?=[A-Z])', '_', text).lower()
        text = re.sub(r'[^a-z0-9]+', '_', text)
        return text.strip('_')

    def _to_pascal_case(self, text: str) -> str:
        """Convert text to PascalCase"""
        parts = text.replace('-', '_').split('_')
        return ''.join(word.capitalize() for word in parts if word)

    def _write_file(self, path: Path, content: str) -> None:
        """Write content to file"""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)
        
        logger.debug(f"Generated: {path}")

