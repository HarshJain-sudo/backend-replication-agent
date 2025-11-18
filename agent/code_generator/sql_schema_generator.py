"""
SQL Schema Generator

Generates SQL schema and migrations from inferred database structure.
"""

from typing import Dict, List, Any
from pathlib import Path
from datetime import datetime
from loguru import logger

from agent.schema_inference import (
    InferredDatabaseSchema,
    TableSchema,
    ColumnSchema,
    ForeignKey,
    Index
)


class SQLSchemaGenerator:
    """
    Generates SQL schema and migration files
    """

    def __init__(self, output_dir: str = "generated_backend"):
        """
        Initialize SQL schema generator
        
        Args:
            output_dir: Output directory for generated SQL
        """
        self.output_dir = Path(output_dir)
        self.migrations_dir = self.output_dir / "migrations"

    def generate_sql_schema(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """
        Generate complete SQL schema
        
        Args:
            db_schema: Inferred database schema
        """
        logger.info("Generating SQL schema...")
        
        # Ensure migrations directory exists
        self.migrations_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate complete schema file
        schema_sql = self._generate_complete_schema(db_schema)
        schema_file = self.output_dir / "schema.sql"
        
        with open(schema_file, 'w') as f:
            f.write(schema_sql)
        
        logger.info(f"Schema generated: {schema_file}")
        
        # Generate initial migration
        migration_sql = self._generate_initial_migration(db_schema)
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        migration_file = self.migrations_dir / \
            f"{timestamp}_initial_schema.sql"
        
        with open(migration_file, 'w') as f:
            f.write(migration_sql)
        
        logger.info(f"Migration generated: {migration_file}")

    def _generate_complete_schema(
        self,
        db_schema: InferredDatabaseSchema
    ) -> str:
        """Generate complete SQL schema"""
        sql_parts = []
        
        # Header comment
        sql_parts.append(self._generate_header())
        
        # Extensions
        sql_parts.append(self._generate_extensions())
        
        # Enums
        if db_schema.enums:
            sql_parts.append(self._generate_enums(db_schema.enums))
        
        # Tables
        for table_name, table in db_schema.tables.items():
            sql_parts.append(self._generate_table(table))
        
        # Foreign keys (added after all tables are created)
        for table_name, table in db_schema.tables.items():
            if table.foreign_keys:
                sql_parts.append(
                    self._generate_foreign_keys(table_name, table)
                )
        
        # Indexes
        for table_name, table in db_schema.tables.items():
            if table.indexes:
                sql_parts.append(
                    self._generate_indexes(table_name, table)
                )
        
        # Triggers for updated_at
        for table_name in db_schema.tables.keys():
            sql_parts.append(
                self._generate_updated_at_trigger(table_name)
            )
        
        return "\n\n".join(sql_parts)

    def _generate_header(self) -> str:
        """Generate SQL file header"""
        return f"""-- =============================================
-- Auto-Generated Database Schema
-- Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
-- =============================================
-- This schema was automatically generated from HAR file analysis
-- Review and adjust as needed for your specific requirements
-- ============================================="""

    def _generate_extensions(self) -> str:
        """Generate PostgreSQL extensions"""
        return """-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";"""

    def _generate_enums(
        self,
        enums: Dict[str, List[str]]
    ) -> str:
        """Generate ENUM types"""
        sql_parts = ["-- Enum Types"]
        
        for enum_name, values in enums.items():
            values_str = ", ".join(f"'{v}'" for v in values)
            sql_parts.append(
                f"CREATE TYPE {enum_name} AS ENUM ({values_str});"
            )
        
        return "\n".join(sql_parts)

    def _generate_table(self, table: TableSchema) -> str:
        """Generate CREATE TABLE statement"""
        sql_parts = [
            f"-- Table: {table.name}",
            f"CREATE TABLE IF NOT EXISTS {table.name} ("
        ]
        
        # Columns
        column_defs = []
        for col_name, col in table.columns.items():
            column_def = self._generate_column_definition(col)
            column_defs.append(f"    {column_def}")
        
        sql_parts.append(",\n".join(column_defs))
        sql_parts.append(");")
        
        # Add comments
        for col_name, col in table.columns.items():
            if hasattr(col, 'description') and col.description:
                sql_parts.append(
                    f"COMMENT ON COLUMN {table.name}.{col_name} IS "
                    f"'{col.description}';"
                )
        
        return "\n".join(sql_parts)

    def _generate_column_definition(self, col: ColumnSchema) -> str:
        """Generate column definition"""
        parts = [col.name, col.db_type]
        
        # Constraints
        if col.primary_key:
            parts.append("PRIMARY KEY")
        
        if not col.nullable and not col.primary_key:
            parts.append("NOT NULL")
        
        if col.unique:
            parts.append("UNIQUE")
        
        if col.default:
            if col.default in ['CURRENT_TIMESTAMP', 'gen_random_uuid()']:
                parts.append(f"DEFAULT {col.default}")
            else:
                parts.append(f"DEFAULT '{col.default}'")
        
        if col.check_constraint:
            parts.append(f"CHECK ({col.check_constraint})")
        
        return " ".join(parts)

    def _generate_foreign_keys(
        self,
        table_name: str,
        table: TableSchema
    ) -> str:
        """Generate foreign key constraints"""
        sql_parts = [f"-- Foreign Keys for {table_name}"]
        
        for fk in table.foreign_keys:
            constraint_name = \
                f"fk_{table_name}_{fk.column}_{fk.referenced_table}"
            
            sql = f"""ALTER TABLE {table_name}
    ADD CONSTRAINT {constraint_name}
    FOREIGN KEY ({fk.column})
    REFERENCES {fk.referenced_table}({fk.referenced_column})
    ON DELETE {fk.on_delete}
    ON UPDATE {fk.on_update};"""
            
            sql_parts.append(sql)
        
        return "\n\n".join(sql_parts)

    def _generate_indexes(
        self,
        table_name: str,
        table: TableSchema
    ) -> str:
        """Generate index definitions"""
        sql_parts = [f"-- Indexes for {table_name}"]
        
        for index in table.indexes:
            columns_str = ", ".join(index.columns)
            unique_str = "UNIQUE " if index.unique else ""
            
            sql = (
                f"CREATE {unique_str}INDEX IF NOT EXISTS {index.name} "
                f"ON {table_name} ({columns_str});"
            )
            
            sql_parts.append(sql)
        
        return "\n".join(sql_parts)

    def _generate_updated_at_trigger(self, table_name: str) -> str:
        """Generate trigger to auto-update updated_at"""
        function_name = "update_updated_at_column"
        trigger_name = f"update_{table_name}_updated_at"
        
        # Create function (only once)
        function_sql = f"""-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION {function_name}()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;"""
        
        # Create trigger
        trigger_sql = f"""-- Trigger for {table_name}
CREATE TRIGGER {trigger_name}
    BEFORE UPDATE ON {table_name}
    FOR EACH ROW
    EXECUTE FUNCTION {function_name}();"""
        
        return f"{function_sql}\n\n{trigger_sql}"

    def _generate_initial_migration(
        self,
        db_schema: InferredDatabaseSchema
    ) -> str:
        """Generate initial migration file"""
        sql_parts = []
        
        # Migration header
        sql_parts.append("""-- =============================================
-- Initial Migration
-- =============================================
-- This migration creates the initial database schema
-- =============================================

BEGIN;""")
        
        # Use the complete schema
        sql_parts.append(self._generate_complete_schema(db_schema))
        
        # Migration footer
        sql_parts.append("""
-- =============================================
-- End of Migration
-- =============================================

COMMIT;""")
        
        return "\n\n".join(sql_parts)

    def generate_migration(
        self,
        migration_name: str,
        up_sql: str,
        down_sql: str = ""
    ) -> str:
        """
        Generate a new migration file
        
        Args:
            migration_name: Name of the migration
            up_sql: SQL for applying migration
            down_sql: SQL for rolling back migration
            
        Returns:
            Path to generated migration file
        """
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{timestamp}_{migration_name}.sql"
        filepath = self.migrations_dir / filename
        
        migration_content = f"""-- =============================================
-- Migration: {migration_name}
-- Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
-- =============================================

-- Up Migration
BEGIN;

{up_sql}

COMMIT;

-- Down Migration (Rollback)
-- Uncomment and run to rollback this migration
-- BEGIN;
-- 
-- {down_sql or '-- Add rollback SQL here'}
-- 
-- COMMIT;
"""
        
        with open(filepath, 'w') as f:
            f.write(migration_content)
        
        logger.info(f"Migration generated: {filepath}")
        return str(filepath)

    def generate_seed_data(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """
        Generate seed data SQL file
        
        Args:
            db_schema: Database schema
        """
        sql_parts = [
            """-- =============================================
-- Seed Data
-- =============================================
-- Sample data for development and testing
-- =============================================

BEGIN;"""
        ]
        
        # Generate sample data for each table
        for table_name, table in db_schema.tables.items():
            sql_parts.append(f"\n-- Sample data for {table_name}")
            sql_parts.append(
                f"-- INSERT INTO {table_name} (...) VALUES (...);"
            )
        
        sql_parts.append("\nCOMMIT;")
        
        seed_file = self.output_dir / "seed.sql"
        with open(seed_file, 'w') as f:
            f.write("\n".join(sql_parts))
        
        logger.info(f"Seed data template generated: {seed_file}")

    def generate_alembic_migration(
        self,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """
        Generate Alembic migration template
        
        Args:
            db_schema: Database schema
        """
        alembic_template = f'''"""Initial migration

Revision ID: 0001
Revises: 
Create Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Upgrade database schema"""
    # Enable extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')
    
    # Create tables
{self._generate_alembic_table_creation(db_schema)}


def downgrade() -> None:
    """Downgrade database schema"""
    # Drop tables
{self._generate_alembic_table_drops(db_schema)}
'''
        
        alembic_dir = self.migrations_dir / "alembic"
        alembic_dir.mkdir(exist_ok=True)
        
        migration_file = alembic_dir / "0001_initial.py"
        with open(migration_file, 'w') as f:
            f.write(alembic_template)
        
        logger.info(f"Alembic migration generated: {migration_file}")

    def _generate_alembic_table_creation(
        self,
        db_schema: InferredDatabaseSchema
    ) -> str:
        """Generate Alembic table creation code"""
        lines = []
        
        for table_name, table in db_schema.tables.items():
            lines.append(f"    # Create {table_name} table")
            lines.append(f"    op.create_table(")
            lines.append(f"        '{table_name}',")
            
            for col_name, col in table.columns.items():
                col_type = self._sqlalchemy_type(col)
                lines.append(f"        sa.Column('{col_name}', {col_type}),")
            
            lines.append(f"    )")
            lines.append("")
        
        return "\n".join(lines)

    def _generate_alembic_table_drops(
        self,
        db_schema: InferredDatabaseSchema
    ) -> str:
        """Generate Alembic table drop code"""
        lines = []
        
        # Drop in reverse order
        for table_name in reversed(list(db_schema.tables.keys())):
            lines.append(f"    op.drop_table('{table_name}')")
        
        return "\n".join(lines)

    def _sqlalchemy_type(self, col: ColumnSchema) -> str:
        """Convert column to SQLAlchemy type string"""
        if col.db_type.startswith('VARCHAR'):
            return f"sa.String({col.max_length or 255})"
        elif col.db_type == 'TEXT':
            return "sa.Text()"
        elif col.db_type == 'INTEGER':
            return "sa.Integer()"
        elif col.db_type == 'BOOLEAN':
            return "sa.Boolean()"
        elif col.db_type == 'TIMESTAMP':
            return "sa.DateTime(timezone=True)"
        elif col.db_type == 'UUID':
            return "postgresql.UUID(as_uuid=True)"
        elif col.db_type == 'JSONB':
            return "postgresql.JSONB()"
        else:
            return "sa.String()"

