"""
Backend Replication Agent Runner

CLI tool to execute the complete agent workflow.
"""

import click
import os
import sys
from pathlib import Path
from typing import Optional
from loguru import logger
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.table import Table

from agent.har_parser import HARParser
from agent.api_inference import APIInferenceEngine
from agent.schema_inference import SchemaInferenceEngine
from agent.business_logic_detector import BusinessLogicDetector
from agent.code_generator.fastapi_generator import FastAPIGenerator
from agent.code_generator.openapi_generator import OpenAPIGenerator
from agent.code_generator.sql_schema_generator import SQLSchemaGenerator
from agent.code_generator.tests_generator import TestsGenerator


console = Console()


class BackendReplicationAgent:
    """
    Main agent class orchestrating the entire workflow
    """

    def __init__(
        self,
        har_file: str,
        output_dir: str = "generated_backend",
        verbose: bool = False
    ):
        """
        Initialize agent
        
        Args:
            har_file: Path to HAR file
            output_dir: Output directory for generated code
            verbose: Enable verbose logging
        """
        self.har_file = har_file
        self.output_dir = output_dir
        self.verbose = verbose
        
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Configure logging"""
        logger.remove()
        
        if self.verbose:
            logger.add(
                sys.stderr,
                level="DEBUG",
                format="<green>{time:HH:mm:ss}</green> | "
                       "<level>{level: <8}</level> | "
                       "<cyan>{name}</cyan>:<cyan>{function}</cyan> - "
                       "<level>{message}</level>"
            )
            logger.add(
                "agent.log",
                rotation="10 MB",
                level="DEBUG"
            )
        else:
            logger.add(
                sys.stderr,
                level="INFO",
                format="<level>{level: <8}</level> | "
                       "<level>{message}</level>"
            )

    def run(self) -> None:
        """Execute the complete agent workflow"""
        console.print(
            Panel.fit(
                "[bold blue]Backend Replication Agent[/bold blue]\n"
                "Analyzing HAR file and generating backend...",
                border_style="blue"
            )
        )
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            
            # Step 1: Parse HAR file
            task1 = progress.add_task(
                "[cyan]Parsing HAR file...",
                total=None
            )
            parsed_har = self._parse_har()
            progress.update(task1, completed=True)
            console.print("[green]✓[/green] HAR file parsed successfully")
            
            # Step 2: Infer API structure
            task2 = progress.add_task(
                "[cyan]Inferring API structure...",
                total=None
            )
            inferred_api = self._infer_api(parsed_har)
            progress.update(task2, completed=True)
            console.print("[green]✓[/green] API structure inferred")
            
            # Step 3: Infer database schema
            task3 = progress.add_task(
                "[cyan]Inferring database schema...",
                total=None
            )
            db_schema = self._infer_schema(inferred_api)
            progress.update(task3, completed=True)
            console.print("[green]✓[/green] Database schema inferred")
            
            # Step 4: Detect business logic
            task4 = progress.add_task(
                "[cyan]Detecting business logic...",
                total=None
            )
            business_logic = self._detect_logic(parsed_har, inferred_api)
            progress.update(task4, completed=True)
            console.print("[green]✓[/green] Business logic detected")
            
            # Step 5: Generate FastAPI backend
            task5 = progress.add_task(
                "[cyan]Generating FastAPI backend...",
                total=None
            )
            self._generate_backend(
                inferred_api,
                db_schema,
                business_logic
            )
            progress.update(task5, completed=True)
            console.print("[green]✓[/green] FastAPI backend generated")
            
            # Step 6: Generate OpenAPI spec
            task6 = progress.add_task(
                "[cyan]Generating OpenAPI specification...",
                total=None
            )
            self._generate_openapi(inferred_api)
            progress.update(task6, completed=True)
            console.print("[green]✓[/green] OpenAPI spec generated")
            
            # Step 7: Generate SQL schema
            task7 = progress.add_task(
                "[cyan]Generating SQL schema...",
                total=None
            )
            self._generate_sql(db_schema)
            progress.update(task7, completed=True)
            console.print("[green]✓[/green] SQL schema generated")
            
            # Step 8: Generate tests
            task8 = progress.add_task(
                "[cyan]Generating test suite...",
                total=None
            )
            self._generate_tests(inferred_api, db_schema)
            progress.update(task8, completed=True)
            console.print("[green]✓[/green] Test suite generated")
        
        # Display summary
        self._display_summary(
            parsed_har,
            inferred_api,
            db_schema,
            business_logic
        )
        
        console.print(
            f"\n[bold green]Success![/bold green] "
            f"Backend generated in: [cyan]{self.output_dir}[/cyan]"
        )
        
        # Display next steps
        self._display_next_steps()

    def _parse_har(self):
        """Parse HAR file"""
        parser = HARParser(verbose=self.verbose)
        return parser.parse_har_file(self.har_file)

    def _infer_api(self, parsed_har):
        """Infer API structure"""
        engine = APIInferenceEngine()
        return engine.infer_api_structure(parsed_har)

    def _infer_schema(self, inferred_api):
        """Infer database schema"""
        engine = SchemaInferenceEngine()
        return engine.infer_database_schema(inferred_api)

    def _detect_logic(self, parsed_har, inferred_api):
        """Detect business logic"""
        detector = BusinessLogicDetector()
        return detector.detect_business_logic(parsed_har, inferred_api)

    def _generate_backend(
        self,
        inferred_api,
        db_schema,
        business_logic
    ):
        """Generate FastAPI backend"""
        generator = FastAPIGenerator(self.output_dir)
        generator.generate_backend(
            inferred_api,
            db_schema,
            business_logic
        )

    def _generate_openapi(self, inferred_api):
        """Generate OpenAPI spec"""
        generator = OpenAPIGenerator(self.output_dir)
        generator.generate_openapi_spec(inferred_api)

    def _generate_sql(self, db_schema):
        """Generate SQL schema"""
        generator = SQLSchemaGenerator(self.output_dir)
        generator.generate_sql_schema(db_schema)

    def _generate_tests(self, inferred_api, db_schema):
        """Generate test suite"""
        generator = TestsGenerator(self.output_dir)
        generator.generate_tests(inferred_api, db_schema)

    def _display_summary(
        self,
        parsed_har,
        inferred_api,
        db_schema,
        business_logic
    ):
        """Display generation summary"""
        console.print("\n[bold]Generation Summary[/bold]")
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Component", style="cyan")
        table.add_column("Count", justify="right", style="green")
        
        table.add_row(
            "API Calls Analyzed",
            str(len(parsed_har.api_calls))
        )
        table.add_row(
            "Endpoints Generated",
            str(len(inferred_api.endpoints))
        )
        table.add_row(
            "Database Tables",
            str(len(db_schema.tables))
        )
        table.add_row(
            "Validation Rules",
            str(sum(
                len(v) for v in business_logic.validation_rules.values()
            ))
        )
        table.add_row(
            "Business Rules",
            str(len(business_logic.business_rules))
        )
        
        console.print(table)

    def _display_next_steps(self):
        """Display next steps for user"""
        console.print(
            Panel(
                "[bold]Next Steps:[/bold]\n\n"
                "1. Review generated code in "
                f"[cyan]{self.output_dir}[/cyan]\n"
                "2. Install dependencies:\n"
                f"   [yellow]cd {self.output_dir} && "
                "pip install -r requirements.txt[/yellow]\n"
                "3. Set up database:\n"
                "   [yellow]psql your_db < schema.sql[/yellow]\n"
                "4. Configure environment:\n"
                "   [yellow]cp .env.template .env[/yellow]\n"
                "   Edit .env with your settings\n"
                "5. Run the backend:\n"
                "   [yellow]cd app && uvicorn main:app --reload[/yellow]\n"
                "6. Run tests:\n"
                "   [yellow]pytest tests/ -v[/yellow]\n"
                "7. View API docs at:\n"
                "   [blue]http://localhost:8000/docs[/blue]",
                title="[bold green]Getting Started[/bold green]",
                border_style="green"
            )
        )


@click.command()
@click.option(
    '--har',
    required=True,
    type=click.Path(exists=True),
    help='Path to HAR file'
)
@click.option(
    '--output',
    default='generated_backend',
    help='Output directory for generated backend'
)
@click.option(
    '--verbose',
    is_flag=True,
    help='Enable verbose logging'
)
def main(har: str, output: str, verbose: bool):
    """
    Backend Replication Agent
    
    Analyzes HAR files and generates complete backend systems.
    
    Example:
    
        python agent/runner.py --har samples/asana.har --output my_backend
    """
    try:
        agent = BackendReplicationAgent(
            har_file=har,
            output_dir=output,
            verbose=verbose
        )
        agent.run()
        
    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}", style="bold")
        sys.exit(1)
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}", style="bold")
        sys.exit(1)
    except Exception as e:
        console.print(
            f"[red]Unexpected error:[/red] {e}",
            style="bold"
        )
        if verbose:
            console.print_exception()
        sys.exit(1)


if __name__ == "__main__":
    main()

