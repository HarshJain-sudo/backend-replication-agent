"""
Schema Inference Engine

Infers database schema from API patterns and response structures.
Detects tables, relationships, constraints, and indexes.
"""

from typing import Dict, List, Any, Set, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from loguru import logger
import re

from agent.api_inference import InferredAPI, FieldSchema, EndpointSpec


@dataclass
class ColumnSchema:
    """Database column schema"""
    name: str
    db_type: str
    nullable: bool = False
    primary_key: bool = False
    unique: bool = False
    default: Optional[Any] = None
    max_length: Optional[int] = None
    check_constraint: Optional[str] = None


@dataclass
class ForeignKey:
    """Foreign key relationship"""
    column: str
    referenced_table: str
    referenced_column: str
    on_delete: str = "CASCADE"
    on_update: str = "CASCADE"


@dataclass
class Index:
    """Database index"""
    name: str
    columns: List[str]
    unique: bool = False


@dataclass
class TableSchema:
    """Complete table schema"""
    name: str
    columns: Dict[str, ColumnSchema] = field(default_factory=dict)
    foreign_keys: List[ForeignKey] = field(default_factory=list)
    indexes: List[Index] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)


@dataclass
class InferredDatabaseSchema:
    """Complete database schema"""
    tables: Dict[str, TableSchema] = field(default_factory=dict)
    enums: Dict[str, List[str]] = field(default_factory=dict)
    relationships: List[Tuple[str, str]] = field(default_factory=list)


class SchemaInferenceEngine:
    """
    Infers database schema from API structure
    """

    # Mapping from API field types to PostgreSQL types
    TYPE_MAPPING = {
        'string': 'VARCHAR',
        'integer': 'INTEGER',
        'number': 'DECIMAL',
        'boolean': 'BOOLEAN',
        'array': 'JSONB',
        'object': 'JSONB',
        'date-time': 'TIMESTAMP',
        'date': 'DATE',
        'time': 'TIME',
        'uuid': 'UUID',
    }

    def __init__(self):
        """Initialize schema inference engine"""
        pass

    def infer_database_schema(
        self,
        inferred_api: InferredAPI
    ) -> InferredDatabaseSchema:
        """
        Infer complete database schema from API structure
        
        Args:
            inferred_api: Inferred API structure
            
        Returns:
            InferredDatabaseSchema object
        """
        logger.info("Starting database schema inference...")
        
        db_schema = InferredDatabaseSchema()
        
        # Extract resource names and their schemas
        resources = self._identify_resources(inferred_api)
        
        # Create table for each resource
        for resource_name, endpoints in resources.items():
            table_schema = self._create_table_schema(
                resource_name,
                endpoints
            )
            db_schema.tables[resource_name] = table_schema
        
        # Infer relationships between tables
        self._infer_relationships(db_schema, inferred_api)
        
        # Infer enums from field schemas
        self._infer_enums(db_schema, inferred_api)
        
        # Add standard fields and indexes
        self._add_standard_fields(db_schema)
        self._add_standard_indexes(db_schema)
        
        logger.info(
            f"Inferred {len(db_schema.tables)} tables, "
            f"{len(db_schema.enums)} enums"
        )
        
        return db_schema

    def _identify_resources(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, List[EndpointSpec]]:
        """
        Identify resource types from API endpoints
        
        Args:
            inferred_api: Inferred API structure
            
        Returns:
            Dict mapping resource names to endpoint specs
        """
        resources = defaultdict(list)
        
        for key, endpoint in inferred_api.endpoints.items():
            # Extract resource name from path
            resource_name = self._extract_resource_name(
                endpoint.path
            )
            resources[resource_name].append(endpoint)
        
        return resources

    def _extract_resource_name(self, path: str) -> str:
        """
        Extract resource name from API path
        
        Args:
            path: API path (e.g., /api/v1/projects/{id})
            
        Returns:
            Resource name (e.g., 'projects')
        """
        # Remove leading/trailing slashes and split
        parts = [p for p in path.strip('/').split('/') 
                 if p and not p.startswith('{')]
        
        # Skip common prefixes
        skip_parts = {'api', 'v1', 'v2', 'v3', 'rest'}
        parts = [p for p in parts if p.lower() not in skip_parts]
        
        # Return the last meaningful part
        if parts:
            return parts[-1]
        
        return 'default'

    def _create_table_schema(
        self,
        table_name: str,
        endpoints: List[EndpointSpec]
    ) -> TableSchema:
        """
        Create table schema from endpoint specs
        
        Args:
            table_name: Name of the table
            endpoints: List of endpoints for this resource
            
        Returns:
            TableSchema object
        """
        table = TableSchema(name=table_name)
        
        # Add primary key
        table.columns['id'] = ColumnSchema(
            name='id',
            db_type='UUID',
            primary_key=True,
            default='gen_random_uuid()'
        )
        
        # Collect all fields from responses
        all_fields = {}
        
        for endpoint in endpoints:
            # Get response schemas (usually status 200)
            if 200 in endpoint.response_schemas:
                response = endpoint.response_schemas[200]
                if response.body:
                    all_fields.update(response.body)
            
            # Also check POST request body for field definitions
            if (endpoint.method == 'POST' and 
                endpoint.request_schema.body):
                all_fields.update(endpoint.request_schema.body)
        
        # Convert fields to columns
        for field_name, field_schema in all_fields.items():
            # Skip nested objects (handle separately)
            if '.' in field_name:
                continue
            
            # Skip special fields
            if field_name in ['id', 'created_at', 'updated_at']:
                continue
            
            column = self._field_to_column(field_name, field_schema)
            table.columns[field_name] = column
        
        return table

    def _field_to_column(
        self,
        field_name: str,
        field_schema: FieldSchema
    ) -> ColumnSchema:
        """
        Convert API field schema to database column schema
        
        Args:
            field_name: Field name
            field_schema: API field schema
            
        Returns:
            ColumnSchema object
        """
        # Determine database type
        db_type = self._map_type(field_schema)
        
        column = ColumnSchema(
            name=field_name,
            db_type=db_type,
            nullable=field_schema.nullable or not field_schema.required
        )
        
        # Add constraints based on field schema
        if field_schema.max_length:
            column.max_length = field_schema.max_length
            if db_type == 'VARCHAR':
                column.db_type = f'VARCHAR({field_schema.max_length})'
        
        # Add check constraints
        if field_schema.minimum is not None or \
           field_schema.maximum is not None:
            constraints = []
            if field_schema.minimum is not None:
                constraints.append(
                    f"{field_name} >= {field_schema.minimum}"
                )
            if field_schema.maximum is not None:
                constraints.append(
                    f"{field_name} <= {field_schema.maximum}"
                )
            column.check_constraint = ' AND '.join(constraints)
        
        # Check if should be unique (common patterns)
        if any(keyword in field_name.lower() 
               for keyword in ['email', 'username', 'slug']):
            column.unique = True
        
        return column

    def _map_type(self, field_schema: FieldSchema) -> str:
        """
        Map API field type to database type
        
        Args:
            field_schema: API field schema
            
        Returns:
            Database type string
        """
        # Check format first for more specific types
        if field_schema.format:
            db_type = self.TYPE_MAPPING.get(
                field_schema.format,
                self.TYPE_MAPPING.get(field_schema.type, 'TEXT')
            )
        else:
            db_type = self.TYPE_MAPPING.get(
                field_schema.type,
                'TEXT'
            )
        
        # Handle special cases
        if field_schema.type == 'string':
            if field_schema.max_length:
                return f'VARCHAR({field_schema.max_length})'
            elif field_schema.enum_values:
                return 'VARCHAR(100)'  # Use VARCHAR for enums
            else:
                return 'TEXT'
        
        return db_type

    def _infer_relationships(
        self,
        db_schema: InferredDatabaseSchema,
        inferred_api: InferredAPI
    ) -> None:
        """
        Infer foreign key relationships between tables
        
        Args:
            db_schema: Database schema being built
            inferred_api: Inferred API structure
        """
        # Look for fields ending with _id or _ids
        for table_name, table in db_schema.tables.items():
            for column_name, column in table.columns.items():
                # Check for foreign key pattern
                if column_name.endswith('_id'):
                    referenced_table = column_name[:-3]
                    
                    # Add 's' to make it plural (simple pluralization)
                    if not referenced_table.endswith('s'):
                        referenced_table += 's'
                    
                    # Check if referenced table exists
                    if referenced_table in db_schema.tables:
                        fk = ForeignKey(
                            column=column_name,
                            referenced_table=referenced_table,
                            referenced_column='id'
                        )
                        table.foreign_keys.append(fk)
                        
                        db_schema.relationships.append(
                            (table_name, referenced_table)
                        )
                        
                        logger.debug(
                            f"Inferred FK: {table_name}.{column_name} "
                            f"-> {referenced_table}.id"
                        )

    def _infer_enums(
        self,
        db_schema: InferredDatabaseSchema,
        inferred_api: InferredAPI
    ) -> None:
        """
        Infer enum types from field schemas
        
        Args:
            db_schema: Database schema being built
            inferred_api: Inferred API structure
        """
        for table_name, table in db_schema.tables.items():
            for column_name, column in table.columns.items():
                # Find corresponding field schema
                enum_values = self._find_enum_values(
                    table_name,
                    column_name,
                    inferred_api
                )
                
                if enum_values:
                    enum_name = f"{table_name}_{column_name}_enum"
                    db_schema.enums[enum_name] = enum_values
                    
                    # Update column type to use enum
                    column.db_type = enum_name.upper()

    def _find_enum_values(
        self,
        table_name: str,
        column_name: str,
        inferred_api: InferredAPI
    ) -> Optional[List[str]]:
        """Find enum values for a specific field"""
        for endpoint in inferred_api.endpoints.values():
            resource = self._extract_resource_name(endpoint.path)
            if resource != table_name:
                continue
            
            # Check response body
            if 200 in endpoint.response_schemas:
                response = endpoint.response_schemas[200]
                if response.body and column_name in response.body:
                    field = response.body[column_name]
                    if field.enum_values:
                        return field.enum_values
        
        return None

    def _add_standard_fields(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """
        Add standard timestamp fields to all tables
        
        Args:
            db_schema: Database schema being built
        """
        for table in db_schema.tables.values():
            # Add created_at if not exists
            if 'created_at' not in table.columns:
                table.columns['created_at'] = ColumnSchema(
                    name='created_at',
                    db_type='TIMESTAMP',
                    nullable=False,
                    default='CURRENT_TIMESTAMP'
                )
            
            # Add updated_at if not exists
            if 'updated_at' not in table.columns:
                table.columns['updated_at'] = ColumnSchema(
                    name='updated_at',
                    db_type='TIMESTAMP',
                    nullable=False,
                    default='CURRENT_TIMESTAMP'
                )

    def _add_standard_indexes(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """
        Add standard indexes to tables
        
        Args:
            db_schema: Database schema being built
        """
        for table_name, table in db_schema.tables.items():
            # Index on created_at for sorting
            table.indexes.append(
                Index(
                    name=f'idx_{table_name}_created_at',
                    columns=['created_at']
                )
            )
            
            # Index on foreign keys
            for fk in table.foreign_keys:
                table.indexes.append(
                    Index(
                        name=f'idx_{table_name}_{fk.column}',
                        columns=[fk.column]
                    )
                )
            
            # Unique indexes on unique columns
            for column_name, column in table.columns.items():
                if column.unique:
                    table.indexes.append(
                        Index(
                            name=f'idx_{table_name}_{column_name}_unique',
                            columns=[column_name],
                            unique=True
                        )
                    )

    def get_schema_summary(
        self,
        db_schema: InferredDatabaseSchema
    ) -> Dict[str, Any]:
        """
        Generate summary of database schema
        
        Args:
            db_schema: Database schema
            
        Returns:
            Summary dictionary
        """
        summary = {
            'total_tables': len(db_schema.tables),
            'total_enums': len(db_schema.enums),
            'total_relationships': len(db_schema.relationships),
            'tables': {}
        }
        
        for table_name, table in db_schema.tables.items():
            summary['tables'][table_name] = {
                'columns': len(table.columns),
                'foreign_keys': len(table.foreign_keys),
                'indexes': len(table.indexes)
            }
        
        return summary

