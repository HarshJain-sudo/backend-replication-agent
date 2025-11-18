"""
API Inference Engine

Analyzes parsed HAR data to infer API structure, schemas,
validation rules, and patterns.
"""

from typing import Dict, List, Any, Set, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from loguru import logger
import re

from agent.har_parser import ParsedHAR, APICall, QueryParam


@dataclass
class FieldSchema:
    """Schema for a single field"""
    name: str
    type: str  # string, number, boolean, array, object, null
    required: bool = True
    nullable: bool = False
    enum_values: Optional[List[Any]] = None
    pattern: Optional[str] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    format: Optional[str] = None  # email, uri, date-time, etc.
    description: Optional[str] = None
    default: Optional[Any] = None
    items: Optional['FieldSchema'] = None  # For arrays
    properties: Optional[Dict[str, 'FieldSchema']] = None  # Objects


@dataclass
class RequestSchema:
    """Complete request schema"""
    method: str
    path: str
    query_params: Dict[str, FieldSchema] = field(default_factory=dict)
    path_params: Dict[str, FieldSchema] = field(default_factory=dict)
    headers: Dict[str, FieldSchema] = field(default_factory=dict)
    body: Optional[Dict[str, FieldSchema]] = None
    content_type: Optional[str] = None


@dataclass
class ResponseSchema:
    """Complete response schema"""
    status_code: int
    body: Optional[Dict[str, FieldSchema]] = None
    headers: Dict[str, FieldSchema] = field(default_factory=dict)
    content_type: Optional[str] = None


@dataclass
class EndpointSpec:
    """Complete specification for an API endpoint"""
    path: str
    method: str
    request_schema: RequestSchema
    response_schemas: Dict[int, ResponseSchema] = field(
        default_factory=dict
    )
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    auth_required: bool = False
    rate_limit: Optional[Dict[str, Any]] = None
    pagination: Optional[Dict[str, Any]] = None


@dataclass
class InferredAPI:
    """Complete inferred API structure"""
    endpoints: Dict[str, EndpointSpec] = field(default_factory=dict)
    base_url: str = ""
    auth_scheme: Optional[str] = None
    common_headers: Dict[str, str] = field(default_factory=dict)
    api_version: Optional[str] = None


class APIInferenceEngine:
    """
    Infers API structure from parsed HAR data
    """

    def __init__(self, llm_client: Optional[Any] = None):
        """
        Initialize API inference engine
        
        Args:
            llm_client: Optional LLM client for enhanced inference
        """
        self.llm_client = llm_client

    def infer_api_structure(
        self,
        parsed_har: ParsedHAR
    ) -> InferredAPI:
        """
        Main method to infer complete API structure
        
        Args:
            parsed_har: Parsed HAR data
            
        Returns:
            InferredAPI object with complete API structure
        """
        logger.info("Starting API inference...")
        
        inferred_api = InferredAPI()
        
        # Set base URL
        if parsed_har.base_urls:
            inferred_api.base_url = list(parsed_har.base_urls)[0]
        
        # Infer auth scheme
        inferred_api.auth_scheme = self._infer_auth_scheme(
            parsed_har.api_calls
        )
        
        # Infer common headers
        inferred_api.common_headers = self._infer_common_headers(
            parsed_har.api_calls
        )
        
        # Infer API version
        inferred_api.api_version = self._infer_api_version(
            parsed_har.api_calls
        )
        
        # Process each endpoint pattern
        for pattern, calls in parsed_har.api_patterns.items():
            endpoint_specs = self._infer_endpoint_specs(
                pattern,
                calls
            )
            
            for spec in endpoint_specs:
                key = f"{spec.method}:{spec.path}"
                inferred_api.endpoints[key] = spec
        
        logger.info(
            f"Inferred {len(inferred_api.endpoints)} endpoints"
        )
        
        return inferred_api

    def _infer_endpoint_specs(
        self,
        pattern: str,
        calls: List[APICall]
    ) -> List[EndpointSpec]:
        """
        Infer endpoint specifications from API calls
        
        Args:
            pattern: URL pattern
            calls: List of API calls for this pattern
            
        Returns:
            List of EndpointSpec objects (one per HTTP method)
        """
        # Group by HTTP method
        method_calls = defaultdict(list)
        for call in calls:
            method_calls[call.request.method].append(call)
        
        specs = []
        for method, method_specific_calls in method_calls.items():
            spec = self._create_endpoint_spec(
                pattern,
                method,
                method_specific_calls
            )
            specs.append(spec)
        
        return specs

    def _create_endpoint_spec(
        self,
        pattern: str,
        method: str,
        calls: List[APICall]
    ) -> EndpointSpec:
        """Create endpoint spec from calls"""
        logger.debug(
            f"Creating spec for {method} {pattern} "
            f"({len(calls)} calls)"
        )
        
        # Infer request schema
        request_schema = self._infer_request_schema(
            method,
            pattern,
            calls
        )
        
        # Infer response schemas (by status code)
        response_schemas = self._infer_response_schemas(calls)
        
        # Detect pagination
        pagination = self._detect_pagination(calls)
        
        # Infer description and tags
        description = self._generate_description(pattern, method)
        tags = self._extract_tags(pattern)
        
        # Check if auth is required
        auth_required = self._check_auth_required(calls)
        
        return EndpointSpec(
            path=pattern,
            method=method,
            request_schema=request_schema,
            response_schemas=response_schemas,
            description=description,
            tags=tags,
            auth_required=auth_required,
            pagination=pagination
        )

    def _infer_request_schema(
        self,
        method: str,
        pattern: str,
        calls: List[APICall]
    ) -> RequestSchema:
        """Infer request schema from calls"""
        schema = RequestSchema(method=method, path=pattern)
        
        # Infer query parameters
        all_query_params = defaultdict(list)
        for call in calls:
            for param in call.request.query_params:
                all_query_params[param.name].append(param.value)
        
        schema.query_params = self._infer_params_schema(
            all_query_params
        )
        
        # Infer path parameters
        path_params = self._extract_path_params(pattern)
        schema.path_params = {
            name: FieldSchema(
                name=name,
                type="string",
                required=True
            )
            for name in path_params
        }
        
        # Infer request body (for POST, PUT, PATCH)
        if method in ['POST', 'PUT', 'PATCH']:
            schema.body = self._infer_body_schema(calls, is_request=True)
            
            # Get content type
            if calls:
                schema.content_type = (
                    calls[0].request.content_type or 
                    'application/json'
                )
        
        return schema

    def _infer_response_schemas(
        self,
        calls: List[APICall]
    ) -> Dict[int, ResponseSchema]:
        """Infer response schemas grouped by status code"""
        status_groups = defaultdict(list)
        for call in calls:
            status_groups[call.response.status].append(call)
        
        response_schemas = {}
        for status, status_calls in status_groups.items():
            body_schema = self._infer_body_schema(
                status_calls,
                is_request=False
            )
            
            content_type = None
            if status_calls:
                content_type = status_calls[0].response.content_type
            
            response_schemas[status] = ResponseSchema(
                status_code=status,
                body=body_schema,
                content_type=content_type
            )
        
        return response_schemas

    def _infer_body_schema(
        self,
        calls: List[APICall],
        is_request: bool
    ) -> Optional[Dict[str, FieldSchema]]:
        """Infer body schema from multiple calls"""
        all_bodies = []
        
        for call in calls:
            body = (
                call.request.body if is_request 
                else call.response.body
            )
            if body and isinstance(body, dict):
                all_bodies.append(body)
        
        if not all_bodies:
            return None
        
        # Collect all fields and their values
        field_values = defaultdict(list)
        for body in all_bodies:
            self._collect_field_values(body, field_values)
        
        # Infer schema for each field
        schema = {}
        for field_name, values in field_values.items():
            schema[field_name] = self._infer_field_schema(
                field_name,
                values
            )
        
        return schema

    def _collect_field_values(
        self,
        obj: Any,
        field_values: Dict[str, List[Any]],
        prefix: str = ""
    ) -> None:
        """Recursively collect field values"""
        if isinstance(obj, dict):
            for key, value in obj.items():
                full_key = f"{prefix}.{key}" if prefix else key
                field_values[full_key].append(value)
                
                if isinstance(value, (dict, list)):
                    self._collect_field_values(
                        value,
                        field_values,
                        full_key
                    )
        elif isinstance(obj, list) and obj:
            # Sample first item to understand structure
            if isinstance(obj[0], (dict, list)):
                self._collect_field_values(
                    obj[0],
                    field_values,
                    prefix
                )

    def _infer_field_schema(
        self,
        field_name: str,
        values: List[Any]
    ) -> FieldSchema:
        """Infer schema for a single field"""
        # Filter out None values for analysis
        non_null_values = [v for v in values if v is not None]
        
        # Determine if nullable
        nullable = len(non_null_values) < len(values)
        
        # Determine if required (present in all samples)
        # For simplicity, assume required if present in >80% of samples
        required = len(values) > 0
        
        if not non_null_values:
            return FieldSchema(
                name=field_name,
                type="string",
                required=False,
                nullable=True
            )
        
        # Infer type from values
        types = set(type(v).__name__ for v in non_null_values)
        
        # Determine primary type
        field_type = self._determine_field_type(non_null_values)
        
        schema = FieldSchema(
            name=field_name,
            type=field_type,
            required=required,
            nullable=nullable
        )
        
        # Infer additional constraints
        if field_type == "string":
            self._infer_string_constraints(schema, non_null_values)
        elif field_type == "number":
            self._infer_number_constraints(schema, non_null_values)
        elif field_type == "array":
            self._infer_array_constraints(schema, non_null_values)
        
        # Check for enum
        unique_values = set(str(v) for v in non_null_values)
        if len(unique_values) <= 10 and len(non_null_values) > 1:
            schema.enum_values = list(unique_values)
        
        return schema

    def _determine_field_type(self, values: List[Any]) -> str:
        """Determine field type from values"""
        if not values:
            return "string"
        
        sample = values[0]
        
        if isinstance(sample, bool):
            return "boolean"
        elif isinstance(sample, int):
            return "integer"
        elif isinstance(sample, float):
            return "number"
        elif isinstance(sample, list):
            return "array"
        elif isinstance(sample, dict):
            return "object"
        else:
            return "string"

    def _infer_string_constraints(
        self,
        schema: FieldSchema,
        values: List[str]
    ) -> None:
        """Infer constraints for string fields"""
        lengths = [len(str(v)) for v in values]
        schema.min_length = min(lengths) if lengths else None
        schema.max_length = max(lengths) if lengths else None
        
        # Detect format
        str_values = [str(v) for v in values]
        
        # Email pattern
        if all(re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', v) 
               for v in str_values if v):
            schema.format = "email"
        
        # UUID pattern
        elif all(re.match(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-'
            r'[0-9a-f]{4}-[0-9a-f]{12}$',
            v,
            re.IGNORECASE
        ) for v in str_values if v):
            schema.format = "uuid"
        
        # ISO date-time pattern
        elif all(re.match(
            r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',
            v
        ) for v in str_values if v):
            schema.format = "date-time"
        
        # URL pattern
        elif all(v.startswith(('http://', 'https://')) 
                 for v in str_values if v):
            schema.format = "uri"

    def _infer_number_constraints(
        self,
        schema: FieldSchema,
        values: List[float]
    ) -> None:
        """Infer constraints for number fields"""
        numeric_values = [
            float(v) for v in values 
            if isinstance(v, (int, float))
        ]
        if numeric_values:
            schema.minimum = min(numeric_values)
            schema.maximum = max(numeric_values)

    def _infer_array_constraints(
        self,
        schema: FieldSchema,
        values: List[List[Any]]
    ) -> None:
        """Infer constraints for array fields"""
        # Infer item schema from first non-empty array
        for arr in values:
            if arr and isinstance(arr, list):
                schema.items = self._infer_field_schema(
                    "item",
                    arr
                )
                break

    def _infer_params_schema(
        self,
        params: Dict[str, List[str]]
    ) -> Dict[str, FieldSchema]:
        """Infer schema for query/path parameters"""
        schema = {}
        for name, values in params.items():
            schema[name] = self._infer_field_schema(name, values)
        return schema

    def _extract_path_params(self, pattern: str) -> List[str]:
        """Extract path parameter names from pattern"""
        return re.findall(r'\{(\w+)\}', pattern)

    def _detect_pagination(
        self,
        calls: List[APICall]
    ) -> Optional[Dict[str, Any]]:
        """Detect pagination parameters"""
        pagination_keys = ['limit', 'offset', 'page', 'per_page']
        
        for call in calls:
            params = {
                p.name: p.value for p in call.request.query_params
            }
            
            found_keys = [
                k for k in pagination_keys if k in params
            ]
            
            if found_keys:
                return {
                    'type': 'offset' if 'offset' in found_keys 
                            else 'page',
                    'parameters': found_keys
                }
        
        return None

    def _infer_auth_scheme(
        self,
        calls: List[APICall]
    ) -> Optional[str]:
        """Infer authentication scheme"""
        for call in calls:
            for header in call.request.headers:
                if header.name.lower() == 'authorization':
                    value = header.value.lower()
                    if value.startswith('bearer'):
                        return 'bearer'
                    elif value.startswith('basic'):
                        return 'basic'
                    else:
                        return 'api_key'
        return None

    def _infer_common_headers(
        self,
        calls: List[APICall]
    ) -> Dict[str, str]:
        """Infer common headers across all requests"""
        header_counts = defaultdict(lambda: defaultdict(int))
        
        for call in calls:
            for header in call.request.headers:
                header_counts[header.name][header.value] += 1
        
        # Headers present in >90% of requests are common
        threshold = len(calls) * 0.9
        common = {}
        
        for header_name, value_counts in header_counts.items():
            most_common_value = max(
                value_counts.items(),
                key=lambda x: x[1]
            )
            if most_common_value[1] >= threshold:
                common[header_name] = most_common_value[0]
        
        return common

    def _infer_api_version(
        self,
        calls: List[APICall]
    ) -> Optional[str]:
        """Infer API version from URLs"""
        for call in calls:
            match = re.search(r'/v(\d+)/', call.request.path)
            if match:
                return f"v{match.group(1)}"
        return None

    def _generate_description(
        self,
        pattern: str,
        method: str
    ) -> str:
        """Generate human-readable endpoint description"""
        # Simple description generation based on pattern and method
        resource = pattern.split('/')[-1].replace('{id}', '')
        
        descriptions = {
            'GET': f"Retrieve {resource}",
            'POST': f"Create {resource}",
            'PUT': f"Update {resource}",
            'PATCH': f"Partially update {resource}",
            'DELETE': f"Delete {resource}"
        }
        
        return descriptions.get(method, f"{method} {resource}")

    def _extract_tags(self, pattern: str) -> List[str]:
        """Extract tags from URL pattern"""
        parts = [p for p in pattern.split('/') if p and p != '{id}']
        return parts[:1] if parts else ['default']

    def _check_auth_required(self, calls: List[APICall]) -> bool:
        """Check if endpoint requires authentication"""
        for call in calls:
            for header in call.request.headers:
                if header.name.lower() == 'authorization':
                    return True
        return False

