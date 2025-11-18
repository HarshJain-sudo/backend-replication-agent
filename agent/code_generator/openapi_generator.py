"""
OpenAPI Specification Generator

Generates OpenAPI 3.0 specification from inferred API structure.
"""

import yaml
from typing import Dict, List, Any, Optional
from pathlib import Path
from loguru import logger

from agent.api_inference import InferredAPI, EndpointSpec, FieldSchema


class OpenAPIGenerator:
    """
    Generates OpenAPI 3.0 specification
    """

    def __init__(self, output_dir: str = "generated_backend"):
        """
        Initialize OpenAPI generator
        
        Args:
            output_dir: Output directory for generated spec
        """
        self.output_dir = Path(output_dir)

    def generate_openapi_spec(
        self,
        inferred_api: InferredAPI
    ) -> None:
        """
        Generate complete OpenAPI 3.0 specification
        
        Args:
            inferred_api: Inferred API structure
        """
        logger.info("Generating OpenAPI specification...")
        
        spec = self._create_base_spec(inferred_api)
        
        # Add paths
        spec['paths'] = self._generate_paths(inferred_api)
        
        # Add components (schemas)
        spec['components'] = self._generate_components(inferred_api)
        
        # Add security schemes if auth is used
        if inferred_api.auth_scheme:
            spec['components']['securitySchemes'] = \
                self._generate_security_schemes(inferred_api)
            spec['security'] = self._generate_security_requirements(
                inferred_api
            )
        
        # Write to file
        output_file = self.output_dir / "api.yml"
        with open(output_file, 'w') as f:
            yaml.dump(spec, f, default_flow_style=False, sort_keys=False)
        
        logger.info(f"OpenAPI spec generated: {output_file}")

    def _create_base_spec(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, Any]:
        """Create base OpenAPI specification structure"""
        return {
            'openapi': '3.0.3',
            'info': {
                'title': 'Replicated Backend API',
                'description': (
                    'Auto-generated API specification from HAR analysis'
                ),
                'version': inferred_api.api_version or '1.0.0',
                'contact': {
                    'name': 'API Support',
                    'email': 'support@example.com'
                }
            },
            'servers': [
                {
                    'url': inferred_api.base_url or 'http://localhost:8000',
                    'description': 'Development server'
                }
            ],
            'tags': self._generate_tags(inferred_api)
        }

    def _generate_tags(
        self,
        inferred_api: InferredAPI
    ) -> List[Dict[str, str]]:
        """Generate API tags from endpoints"""
        tags = set()
        for endpoint in inferred_api.endpoints.values():
            tags.update(endpoint.tags)
        
        return [
            {
                'name': tag,
                'description': f'{tag.capitalize()} operations'
            }
            for tag in sorted(tags)
        ]

    def _generate_paths(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, Any]:
        """Generate paths section of OpenAPI spec"""
        paths = {}
        
        for key, endpoint in inferred_api.endpoints.items():
            path = endpoint.path
            method = endpoint.method.lower()
            
            if path not in paths:
                paths[path] = {}
            
            paths[path][method] = self._generate_operation(endpoint)
        
        return paths

    def _generate_operation(
        self,
        endpoint: EndpointSpec
    ) -> Dict[str, Any]:
        """Generate operation object for an endpoint"""
        operation = {
            'summary': endpoint.description or f'{endpoint.method} {endpoint.path}',
            'tags': endpoint.tags,
            'operationId': self._generate_operation_id(endpoint),
        }
        
        # Add parameters (path, query)
        parameters = self._generate_parameters(endpoint)
        if parameters:
            operation['parameters'] = parameters
        
        # Add request body
        if endpoint.request_schema.body:
            operation['requestBody'] = self._generate_request_body(
                endpoint
            )
        
        # Add responses
        operation['responses'] = self._generate_responses(endpoint)
        
        # Add security if required
        if endpoint.auth_required:
            operation['security'] = [{'bearerAuth': []}]
        
        return operation

    def _generate_operation_id(self, endpoint: EndpointSpec) -> str:
        """Generate operation ID"""
        # Convert path to operation ID
        path_parts = [
            p for p in endpoint.path.split('/')
            if p and not p.startswith('{')
        ]
        
        # Remove common prefixes
        path_parts = [
            p for p in path_parts
            if p.lower() not in ['api', 'v1', 'v2', 'v3']
        ]
        
        operation_name = '_'.join(path_parts)
        method = endpoint.method.lower()
        
        return f'{method}_{operation_name}'

    def _generate_parameters(
        self,
        endpoint: EndpointSpec
    ) -> List[Dict[str, Any]]:
        """Generate parameters for an endpoint"""
        parameters = []
        
        # Path parameters
        for param_name, param_schema in \
                endpoint.request_schema.path_params.items():
            parameters.append({
                'name': param_name,
                'in': 'path',
                'required': True,
                'schema': self._field_to_openapi_schema(param_schema)
            })
        
        # Query parameters
        for param_name, param_schema in \
                endpoint.request_schema.query_params.items():
            parameters.append({
                'name': param_name,
                'in': 'query',
                'required': param_schema.required,
                'schema': self._field_to_openapi_schema(param_schema)
            })
        
        # Add pagination parameters for GET list endpoints
        if (endpoint.method == 'GET' and 
            not endpoint.request_schema.path_params and
            endpoint.pagination):
            if 'limit' not in endpoint.request_schema.query_params:
                parameters.append({
                    'name': 'limit',
                    'in': 'query',
                    'required': False,
                    'schema': {
                        'type': 'integer',
                        'default': 20,
                        'minimum': 1,
                        'maximum': 100
                    }
                })
            
            if 'offset' not in endpoint.request_schema.query_params:
                parameters.append({
                    'name': 'offset',
                    'in': 'query',
                    'required': False,
                    'schema': {
                        'type': 'integer',
                        'default': 0,
                        'minimum': 0
                    }
                })
        
        return parameters

    def _generate_request_body(
        self,
        endpoint: EndpointSpec
    ) -> Dict[str, Any]:
        """Generate request body specification"""
        if not endpoint.request_schema.body:
            return {}
        
        schema_name = self._get_schema_name(endpoint, 'Request')
        
        return {
            'required': True,
            'content': {
                endpoint.request_schema.content_type or 
                'application/json': {
                    'schema': {
                        '$ref': f'#/components/schemas/{schema_name}'
                    }
                }
            }
        }

    def _generate_responses(
        self,
        endpoint: EndpointSpec
    ) -> Dict[str, Any]:
        """Generate responses specification"""
        responses = {}
        
        for status, response_schema in \
                endpoint.response_schemas.items():
            response_obj = {
                'description': self._get_status_description(status)
            }
            
            if response_schema.body:
                schema_name = self._get_schema_name(
                    endpoint,
                    'Response'
                )
                
                response_obj['content'] = {
                    response_schema.content_type or 'application/json': {
                        'schema': {
                            '$ref': f'#/components/schemas/{schema_name}'
                        }
                    }
                }
            
            responses[str(status)] = response_obj
        
        # Add common error responses
        if '404' not in responses and \
           endpoint.request_schema.path_params:
            responses['404'] = {
                'description': 'Resource not found',
                'content': {
                    'application/json': {
                        'schema': {
                            '$ref': '#/components/schemas/Error'
                        }
                    }
                }
            }
        
        if '400' not in responses:
            responses['400'] = {
                'description': 'Bad request',
                'content': {
                    'application/json': {
                        'schema': {
                            '$ref': '#/components/schemas/Error'
                        }
                    }
                }
            }
        
        return responses

    def _get_status_description(self, status: int) -> str:
        """Get description for HTTP status code"""
        descriptions = {
            200: 'Successful operation',
            201: 'Resource created',
            204: 'No content',
            400: 'Bad request',
            401: 'Unauthorized',
            403: 'Forbidden',
            404: 'Resource not found',
            500: 'Internal server error'
        }
        return descriptions.get(status, f'Status {status}')

    def _generate_components(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, Any]:
        """Generate components section"""
        components = {
            'schemas': {}
        }
        
        # Generate schemas for each endpoint
        for endpoint in inferred_api.endpoints.values():
            # Request schema
            if endpoint.request_schema.body:
                schema_name = self._get_schema_name(endpoint, 'Request')
                components['schemas'][schema_name] = \
                    self._generate_schema_object(
                        endpoint.request_schema.body
                    )
            
            # Response schemas
            for status, response_schema in \
                    endpoint.response_schemas.items():
                if response_schema.body:
                    schema_name = self._get_schema_name(
                        endpoint,
                        'Response'
                    )
                    components['schemas'][schema_name] = \
                        self._generate_schema_object(
                            response_schema.body
                        )
        
        # Add common schemas
        components['schemas']['Error'] = {
            'type': 'object',
            'properties': {
                'message': {
                    'type': 'string',
                    'description': 'Error message'
                },
                'detail': {
                    'type': 'string',
                    'description': 'Detailed error information'
                }
            }
        }
        
        return components

    def _generate_schema_object(
        self,
        fields: Dict[str, FieldSchema]
    ) -> Dict[str, Any]:
        """Generate schema object from fields"""
        schema = {
            'type': 'object',
            'properties': {},
            'required': []
        }
        
        for field_name, field_schema in fields.items():
            schema['properties'][field_name] = \
                self._field_to_openapi_schema(field_schema)
            
            if field_schema.required:
                schema['required'].append(field_name)
        
        if not schema['required']:
            del schema['required']
        
        return schema

    def _field_to_openapi_schema(
        self,
        field_schema: FieldSchema
    ) -> Dict[str, Any]:
        """Convert field schema to OpenAPI schema"""
        # Map types
        type_map = {
            'string': 'string',
            'integer': 'integer',
            'number': 'number',
            'boolean': 'boolean',
            'array': 'array',
            'object': 'object'
        }
        
        schema = {
            'type': type_map.get(field_schema.type, 'string')
        }
        
        # Add format
        if field_schema.format:
            schema['format'] = field_schema.format
        
        # Add string constraints
        if field_schema.type == 'string':
            if field_schema.min_length:
                schema['minLength'] = field_schema.min_length
            if field_schema.max_length:
                schema['maxLength'] = field_schema.max_length
            if field_schema.pattern:
                schema['pattern'] = field_schema.pattern
        
        # Add number constraints
        if field_schema.type in ['integer', 'number']:
            if field_schema.minimum is not None:
                schema['minimum'] = field_schema.minimum
            if field_schema.maximum is not None:
                schema['maximum'] = field_schema.maximum
        
        # Add enum
        if field_schema.enum_values:
            schema['enum'] = field_schema.enum_values
        
        # Add array items
        if field_schema.type == 'array' and field_schema.items:
            schema['items'] = self._field_to_openapi_schema(
                field_schema.items
            )
        
        # Add nullable
        if field_schema.nullable:
            schema['nullable'] = True
        
        # Add description
        if field_schema.description:
            schema['description'] = field_schema.description
        
        return schema

    def _get_schema_name(
        self,
        endpoint: EndpointSpec,
        suffix: str
    ) -> str:
        """Generate schema name for endpoint"""
        # Get resource name from tags
        if endpoint.tags:
            resource = endpoint.tags[0].rstrip('s')
        else:
            resource = 'Resource'
        
        # Convert to PascalCase
        resource = ''.join(
            word.capitalize()
            for word in resource.replace('-', '_').split('_')
        )
        
        return f'{resource}{suffix}'

    def _generate_security_schemes(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, Any]:
        """Generate security schemes"""
        schemes = {}
        
        if inferred_api.auth_scheme == 'bearer':
            schemes['bearerAuth'] = {
                'type': 'http',
                'scheme': 'bearer',
                'bearerFormat': 'JWT'
            }
        elif inferred_api.auth_scheme == 'basic':
            schemes['basicAuth'] = {
                'type': 'http',
                'scheme': 'basic'
            }
        elif inferred_api.auth_scheme == 'api_key':
            schemes['apiKey'] = {
                'type': 'apiKey',
                'in': 'header',
                'name': 'X-API-Key'
            }
        
        return schemes

    def _generate_security_requirements(
        self,
        inferred_api: InferredAPI
    ) -> List[Dict[str, List[str]]]:
        """Generate global security requirements"""
        if inferred_api.auth_scheme == 'bearer':
            return [{'bearerAuth': []}]
        elif inferred_api.auth_scheme == 'basic':
            return [{'basicAuth': []}]
        elif inferred_api.auth_scheme == 'api_key':
            return [{'apiKey': []}]
        
        return []

