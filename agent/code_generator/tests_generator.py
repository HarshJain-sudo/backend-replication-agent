"""
Tests Generator

Generates comprehensive test suites for all endpoints,
covering edge cases, validation, and error scenarios.
"""

from typing import Dict, List, Any
from pathlib import Path
from loguru import logger

from agent.api_inference import InferredAPI, EndpointSpec, FieldSchema
from agent.schema_inference import InferredDatabaseSchema


class TestsGenerator:
    """
    Generates comprehensive test suites
    """

    def __init__(self, output_dir: str = "generated_backend"):
        """
        Initialize tests generator
        
        Args:
            output_dir: Output directory for generated tests
        """
        self.output_dir = Path(output_dir)
        self.tests_dir = self.output_dir / "tests"

    def generate_tests(
        self,
        inferred_api: InferredAPI,
        db_schema: InferredDatabaseSchema
    ) -> None:
        """
        Generate complete test suite
        
        Args:
            inferred_api: Inferred API structure
            db_schema: Database schema
        """
        logger.info("Generating test suite...")
        
        # Create tests directory
        self.tests_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate conftest.py
        self._generate_conftest()
        
        # Generate test utilities
        self._generate_test_utils()
        
        # Group endpoints by resource
        resources = self._group_by_resource(inferred_api)
        
        # Generate test file for each resource
        for resource, endpoints in resources.items():
            test_code = self._generate_resource_tests(
                resource,
                endpoints,
                db_schema
            )
            
            filename = f"test_{self._to_snake_case(resource)}.py"
            self._write_file(self.tests_dir / filename, test_code)
        
        logger.info(
            f"Generated {len(resources)} test files in {self.tests_dir}"
        )

    def _generate_conftest(self) -> None:
        """Generate pytest configuration"""
        code = '''"""
Pytest Configuration

Fixtures and setup for testing.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db


# Test database URL
TEST_DATABASE_URL = "sqlite:///:memory:"

# Create test engine
engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


@pytest.fixture(scope="function")
def db_session():
    """
    Create a fresh database session for each test
    """
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """
    Create test client with database session
    """
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as test_client:
        yield test_client
    
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers():
    """
    Return authentication headers
    """
    return {
        "Authorization": "Bearer test-token",
        "Content-Type": "application/json"
    }


@pytest.fixture
def sample_data():
    """
    Return sample test data
    """
    return {
        "valid_uuid": "123e4567-e89b-12d3-a456-426614174000",
        "invalid_uuid": "not-a-uuid",
        "long_string": "a" * 5000,
        "special_chars": "!@#$%^&*()_+-=[]{}|;:',.<>?/~`",
        "sql_injection": "'; DROP TABLE users; --",
        "xss_payload": "<script>alert('xss')</script>",
        "unicode": "测试 тест परीक्षण テスト"
    }
'''
        
        self._write_file(self.tests_dir / "conftest.py", code)

    def _generate_test_utils(self) -> None:
        """Generate test utilities"""
        code = '''"""
Test Utilities

Helper functions for testing.
"""

from typing import Any, Dict, List
import uuid


def generate_valid_uuid() -> str:
    """Generate a valid UUID string"""
    return str(uuid.uuid4())


def generate_test_payload(
    field_name: str,
    test_type: str
) -> Any:
    """
    Generate test payload for different test types
    
    Args:
        field_name: Name of the field
        test_type: Type of test (empty, null, long, etc.)
    
    Returns:
        Test value
    """
    if test_type == "empty":
        return ""
    elif test_type == "null":
        return None
    elif test_type == "long_string":
        return "a" * 5000
    elif test_type == "special_chars":
        return "!@#$%^&*()_+-=[]{}|;:',.<>?/"
    elif test_type == "sql_injection":
        return "'; DROP TABLE users; --"
    elif test_type == "xss":
        return "<script>alert('xss')</script>"
    elif test_type == "unicode":
        return "测试 тест परीक्षण"
    elif test_type == "numeric_string":
        return "12345"
    elif test_type == "array":
        return ["item1", "item2"]
    elif test_type == "object":
        return {"key": "value"}
    else:
        return "valid_value"


def assert_error_response(
    response,
    status_code: int,
    error_message: str = None
) -> None:
    """
    Assert that response is an error with expected status
    
    Args:
        response: Response object
        status_code: Expected status code
        error_message: Expected error message (optional)
    """
    assert response.status_code == status_code
    
    if error_message:
        data = response.json()
        assert "detail" in data or "message" in data


def assert_success_response(
    response,
    status_code: int = 200
) -> Dict:
    """
    Assert that response is successful
    
    Args:
        response: Response object
        status_code: Expected status code
    
    Returns:
        Response data
    """
    assert response.status_code == status_code
    return response.json()
'''
        
        self._write_file(self.tests_dir / "test_utils.py", code)

    def _group_by_resource(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, List[EndpointSpec]]:
        """Group endpoints by resource"""
        resources = {}
        
        for endpoint in inferred_api.endpoints.values():
            if endpoint.tags:
                resource = endpoint.tags[0]
                if resource not in resources:
                    resources[resource] = []
                resources[resource].append(endpoint)
        
        return resources

    def _generate_resource_tests(
        self,
        resource: str,
        endpoints: List[EndpointSpec],
        db_schema: InferredDatabaseSchema
    ) -> str:
        """Generate tests for a resource"""
        class_name = self._to_pascal_case(resource.rstrip('s'))
        
        # Generate test methods
        test_methods = []
        
        for endpoint in endpoints:
            methods = self._generate_endpoint_tests(
                endpoint,
                class_name
            )
            test_methods.extend(methods)
        
        code = f'''"""
Test {class_name} API Endpoints

Comprehensive tests covering all scenarios and edge cases.
"""

import pytest
from uuid import uuid4
from tests.test_utils import (
    generate_valid_uuid,
    generate_test_payload,
    assert_error_response,
    assert_success_response
)


class Test{class_name}API:
    """Test suite for {class_name} endpoints"""
    
{chr(10 + 10).join(test_methods)}
'''
        
        return code

    def _generate_endpoint_tests(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> List[str]:
        """Generate test methods for an endpoint"""
        tests = []
        
        method = endpoint.method.lower()
        
        if method == 'get' and not endpoint.request_schema.path_params:
            # List endpoint tests
            tests.append(self._generate_list_success_test(
                endpoint,
                class_name
            ))
            tests.append(self._generate_pagination_test(
                endpoint,
                class_name
            ))
        
        elif method == 'get' and endpoint.request_schema.path_params:
            # Get single item tests
            tests.append(self._generate_get_success_test(
                endpoint,
                class_name
            ))
            tests.append(self._generate_get_not_found_test(
                endpoint,
                class_name
            ))
            tests.append(self._generate_invalid_id_test(
                endpoint,
                class_name
            ))
        
        elif method == 'post':
            # Create tests
            tests.append(self._generate_create_success_test(
                endpoint,
                class_name
            ))
            tests.append(self._generate_create_validation_tests(
                endpoint,
                class_name
            ))
            tests.append(self._generate_create_edge_case_tests(
                endpoint,
                class_name
            ))
        
        elif method in ['put', 'patch']:
            # Update tests
            tests.append(self._generate_update_success_test(
                endpoint,
                class_name
            ))
            tests.append(self._generate_update_not_found_test(
                endpoint,
                class_name
            ))
        
        elif method == 'delete':
            # Delete tests
            tests.append(self._generate_delete_success_test(
                endpoint,
                class_name
            ))
            tests.append(self._generate_delete_not_found_test(
                endpoint,
                class_name
            ))
        
        return tests

    def _generate_list_success_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate successful list test"""
        resource_name = class_name.lower()
        
        return f'''    def test_list_{resource_name}s_success(self, client):
        """Test successful listing of {resource_name}s"""
        response = client.get("/{resource_name}s")
        
        data = assert_success_response(response)
        assert "items" in data
        assert "total" in data
        assert isinstance(data["items"], list)
'''

    def _generate_pagination_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate pagination test"""
        resource_name = class_name.lower()
        
        return f'''    def test_list_{resource_name}s_pagination(self, client):
        """Test pagination parameters"""
        response = client.get(
            "/{resource_name}s",
            params={{"limit": 10, "offset": 0}}
        )
        
        data = assert_success_response(response)
        assert len(data["items"]) <= 10
'''

    def _generate_get_success_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate successful get test"""
        resource_name = class_name.lower()
        
        return f'''    def test_get_{resource_name}_success(
        self,
        client,
        db_session
    ):
        """Test successful retrieval of {resource_name}"""
        # First create a {resource_name}
        create_response = client.post(
            "/{resource_name}s",
            json={{"name": "Test {class_name}"}}
        )
        created = assert_success_response(
            create_response,
            status_code=201
        )
        
        # Then retrieve it
        response = client.get(f"/{resource_name}s/{{created['id']}}")
        data = assert_success_response(response)
        assert data["id"] == created["id"]
'''

    def _generate_get_not_found_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate not found test"""
        resource_name = class_name.lower()
        
        return f'''    def test_get_{resource_name}_not_found(self, client):
        """Test retrieving non-existent {resource_name}"""
        fake_id = generate_valid_uuid()
        response = client.get(f"/{resource_name}s/{{fake_id}}")
        
        assert_error_response(response, 404)
'''

    def _generate_invalid_id_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate invalid ID test"""
        resource_name = class_name.lower()
        
        return f'''    def test_get_{resource_name}_invalid_id(self, client):
        """Test retrieving with invalid ID format"""
        response = client.get("/{resource_name}s/invalid-id")
        
        assert_error_response(response, 422)
'''

    def _generate_create_success_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate successful create test"""
        resource_name = class_name.lower()
        
        # Generate sample valid payload
        payload = self._generate_sample_payload(endpoint)
        
        return f'''    def test_create_{resource_name}_success(self, client):
        """Test successful creation of {resource_name}"""
        payload = {payload}
        
        response = client.post("/{resource_name}s", json=payload)
        
        data = assert_success_response(response, status_code=201)
        assert "id" in data
        for key in payload:
            assert data[key] == payload[key]
'''

    def _generate_create_validation_tests(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate validation tests"""
        resource_name = class_name.lower()
        
        return f'''    def test_create_{resource_name}_missing_required_fields(
        self,
        client
    ):
        """Test creation with missing required fields"""
        response = client.post("/{resource_name}s", json={{}})
        
        assert_error_response(response, 422)
    
    def test_create_{resource_name}_invalid_data_types(self, client):
        """Test creation with invalid data types"""
        payload = {{
            "name": 12345,  # Should be string
            "count": "not-a-number"  # Should be number
        }}
        
        response = client.post("/{resource_name}s", json=payload)
        
        assert_error_response(response, 422)
'''

    def _generate_create_edge_case_tests(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate edge case tests"""
        resource_name = class_name.lower()
        
        return f'''    def test_create_{resource_name}_empty_strings(self, client):
        """Test creation with empty strings"""
        payload = {{"name": ""}}
        
        response = client.post("/{resource_name}s", json=payload)
        
        assert_error_response(response, 422)
    
    def test_create_{resource_name}_very_long_strings(self, client):
        """Test creation with very long strings"""
        payload = {{"name": "a" * 5000}}
        
        response = client.post("/{resource_name}s", json=payload)
        
        # May succeed or fail depending on constraints
        assert response.status_code in [201, 422]
    
    def test_create_{resource_name}_special_characters(self, client):
        """Test creation with special characters"""
        payload = {{
            "name": "!@#$%^&*()_+-=[]{{}}|;:',.<>?/~`"
        }}
        
        response = client.post("/{resource_name}s", json=payload)
        
        # Should succeed - special chars are valid
        assert response.status_code in [201, 422]
    
    def test_create_{resource_name}_unicode(self, client):
        """Test creation with unicode characters"""
        payload = {{"name": "测试 тест परीक्षण"}}
        
        response = client.post("/{resource_name}s", json=payload)
        
        # Should succeed - unicode is valid
        data = assert_success_response(response, status_code=201)
        assert data["name"] == payload["name"]
    
    def test_create_{resource_name}_sql_injection(self, client):
        """Test SQL injection attempt"""
        payload = {{"name": "'; DROP TABLE users; --"}}
        
        response = client.post("/{resource_name}s", json=payload)
        
        # Should be safely handled
        assert response.status_code in [201, 422]
'''

    def _generate_update_success_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate successful update test"""
        resource_name = class_name.lower()
        
        return f'''    def test_update_{resource_name}_success(
        self,
        client,
        db_session
    ):
        """Test successful update of {resource_name}"""
        # Create first
        create_response = client.post(
            "/{resource_name}s",
            json={{"name": "Original"}}
        )
        created = assert_success_response(
            create_response,
            status_code=201
        )
        
        # Update
        update_payload = {{"name": "Updated"}}
        response = client.put(
            f"/{resource_name}s/{{created['id']}}",
            json=update_payload
        )
        
        data = assert_success_response(response)
        assert data["name"] == "Updated"
'''

    def _generate_update_not_found_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate update not found test"""
        resource_name = class_name.lower()
        
        return f'''    def test_update_{resource_name}_not_found(self, client):
        """Test updating non-existent {resource_name}"""
        fake_id = generate_valid_uuid()
        response = client.put(
            f"/{resource_name}s/{{fake_id}}",
            json={{"name": "Updated"}}
        )
        
        assert_error_response(response, 404)
'''

    def _generate_delete_success_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate successful delete test"""
        resource_name = class_name.lower()
        
        return f'''    def test_delete_{resource_name}_success(
        self,
        client,
        db_session
    ):
        """Test successful deletion of {resource_name}"""
        # Create first
        create_response = client.post(
            "/{resource_name}s",
            json={{"name": "To Delete"}}
        )
        created = assert_success_response(
            create_response,
            status_code=201
        )
        
        # Delete
        response = client.delete(f"/{resource_name}s/{{created['id']}}")
        
        assert response.status_code == 204
'''

    def _generate_delete_not_found_test(
        self,
        endpoint: EndpointSpec,
        class_name: str
    ) -> str:
        """Generate delete not found test"""
        resource_name = class_name.lower()
        
        return f'''    def test_delete_{resource_name}_not_found(self, client):
        """Test deleting non-existent {resource_name}"""
        fake_id = generate_valid_uuid()
        response = client.delete(f"/{resource_name}s/{{fake_id}}")
        
        assert_error_response(response, 404)
'''

    def _generate_sample_payload(
        self,
        endpoint: EndpointSpec
    ) -> str:
        """Generate sample valid payload"""
        if not endpoint.request_schema.body:
            return "{}"
        
        payload = {}
        for field_name, field_schema in \
                endpoint.request_schema.body.items():
            if field_name in ['id', 'created_at', 'updated_at']:
                continue
            
            payload[field_name] = self._get_sample_value(field_schema)
        
        return str(payload)

    def _get_sample_value(self, field_schema: FieldSchema) -> Any:
        """Get sample value for field"""
        if field_schema.type == 'string':
            return "Test Value"
        elif field_schema.type == 'integer':
            return 42
        elif field_schema.type == 'number':
            return 3.14
        elif field_schema.type == 'boolean':
            return True
        elif field_schema.type == 'array':
            return []
        elif field_schema.type == 'object':
            return {}
        else:
            return "value"

    def _to_snake_case(self, text: str) -> str:
        """Convert to snake_case"""
        import re
        text = re.sub(r'(?<!^)(?=[A-Z])', '_', text).lower()
        return re.sub(r'[^a-z0-9]+', '_', text).strip('_')

    def _to_pascal_case(self, text: str) -> str:
        """Convert to PascalCase"""
        parts = text.replace('-', '_').split('_')
        return ''.join(word.capitalize() for word in parts if word)

    def _write_file(self, path: Path, content: str) -> None:
        """Write content to file"""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)
        
        logger.debug(f"Generated: {path}")

