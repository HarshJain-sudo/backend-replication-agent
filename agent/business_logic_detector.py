"""
Business Logic Detector

Identifies business logic patterns, validation rules, and conditional
behaviors from API responses and request patterns.
"""

from typing import Dict, List, Any, Set, Optional
from dataclasses import dataclass, field
from collections import defaultdict
from loguru import logger

from agent.api_inference import InferredAPI, EndpointSpec, FieldSchema
from agent.har_parser import ParsedHAR, APICall


@dataclass
class ValidationRule:
    """Represents a validation rule"""
    field_name: str
    rule_type: str  # required, min_length, max_length, pattern, etc.
    value: Any
    error_message: Optional[str] = None


@dataclass
class ConditionalField:
    """Field that appears conditionally"""
    field_name: str
    condition: str
    dependent_field: Optional[str] = None
    dependent_value: Optional[Any] = None


@dataclass
class PermissionRule:
    """Permission-based access rule"""
    resource: str
    action: str
    required_role: Optional[str] = None
    condition: Optional[str] = None


@dataclass
class BusinessRule:
    """Generic business rule"""
    rule_id: str
    description: str
    rule_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DetectedBusinessLogic:
    """Complete business logic detection results"""
    validation_rules: Dict[str, List[ValidationRule]] = field(
        default_factory=dict
    )
    conditional_fields: Dict[str, List[ConditionalField]] = field(
        default_factory=dict
    )
    permission_rules: List[PermissionRule] = field(default_factory=list)
    business_rules: List[BusinessRule] = field(default_factory=list)
    state_machines: Dict[str, List[str]] = field(default_factory=dict)


class BusinessLogicDetector:
    """
    Detects business logic patterns from API behavior
    """

    def __init__(self):
        """Initialize business logic detector"""
        pass

    def detect_business_logic(
        self,
        parsed_har: ParsedHAR,
        inferred_api: InferredAPI
    ) -> DetectedBusinessLogic:
        """
        Main method to detect all business logic patterns
        
        Args:
            parsed_har: Parsed HAR data
            inferred_api: Inferred API structure
            
        Returns:
            DetectedBusinessLogic object
        """
        logger.info("Starting business logic detection...")
        
        logic = DetectedBusinessLogic()
        
        # Detect validation rules
        logic.validation_rules = self._detect_validation_rules(
            inferred_api
        )
        
        # Detect conditional fields
        logic.conditional_fields = self._detect_conditional_fields(
            parsed_har,
            inferred_api
        )
        
        # Detect permission rules
        logic.permission_rules = self._detect_permission_rules(
            parsed_har
        )
        
        # Detect generic business rules
        logic.business_rules = self._detect_business_rules(
            parsed_har,
            inferred_api
        )
        
        # Detect state machines
        logic.state_machines = self._detect_state_machines(
            inferred_api
        )
        
        total_rules = sum(
            len(v) for v in logic.validation_rules.values()
        )
        logger.info(f"Detected {total_rules} validation rules")
        
        return logic

    def _detect_validation_rules(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, List[ValidationRule]]:
        """
        Detect validation rules from API schemas
        
        Args:
            inferred_api: Inferred API structure
            
        Returns:
            Dict mapping endpoints to validation rules
        """
        validation_rules = {}
        
        for key, endpoint in inferred_api.endpoints.items():
            rules = []
            
            # Extract rules from request body
            if endpoint.request_schema.body:
                for field_name, field_schema in \
                        endpoint.request_schema.body.items():
                    field_rules = self._extract_field_rules(
                        field_name,
                        field_schema
                    )
                    rules.extend(field_rules)
            
            # Extract rules from query params
            for param_name, param_schema in \
                    endpoint.request_schema.query_params.items():
                param_rules = self._extract_field_rules(
                    param_name,
                    param_schema
                )
                rules.extend(param_rules)
            
            if rules:
                validation_rules[key] = rules
        
        return validation_rules

    def _extract_field_rules(
        self,
        field_name: str,
        field_schema: FieldSchema
    ) -> List[ValidationRule]:
        """Extract validation rules from field schema"""
        rules = []
        
        # Required rule
        if field_schema.required:
            rules.append(
                ValidationRule(
                    field_name=field_name,
                    rule_type='required',
                    value=True,
                    error_message=f"{field_name} is required"
                )
            )
        
        # String validation rules
        if field_schema.type == 'string':
            if field_schema.min_length:
                rules.append(
                    ValidationRule(
                        field_name=field_name,
                        rule_type='min_length',
                        value=field_schema.min_length,
                        error_message=(
                            f"{field_name} must be at least "
                            f"{field_schema.min_length} characters"
                        )
                    )
                )
            
            if field_schema.max_length:
                rules.append(
                    ValidationRule(
                        field_name=field_name,
                        rule_type='max_length',
                        value=field_schema.max_length,
                        error_message=(
                            f"{field_name} must be at most "
                            f"{field_schema.max_length} characters"
                        )
                    )
                )
            
            if field_schema.pattern:
                rules.append(
                    ValidationRule(
                        field_name=field_name,
                        rule_type='pattern',
                        value=field_schema.pattern,
                        error_message=(
                            f"{field_name} format is invalid"
                        )
                    )
                )
            
            if field_schema.format:
                rules.append(
                    ValidationRule(
                        field_name=field_name,
                        rule_type='format',
                        value=field_schema.format,
                        error_message=(
                            f"{field_name} must be a valid "
                            f"{field_schema.format}"
                        )
                    )
                )
        
        # Number validation rules
        if field_schema.type in ['integer', 'number']:
            if field_schema.minimum is not None:
                rules.append(
                    ValidationRule(
                        field_name=field_name,
                        rule_type='minimum',
                        value=field_schema.minimum,
                        error_message=(
                            f"{field_name} must be at least "
                            f"{field_schema.minimum}"
                        )
                    )
                )
            
            if field_schema.maximum is not None:
                rules.append(
                    ValidationRule(
                        field_name=field_name,
                        rule_type='maximum',
                        value=field_schema.maximum,
                        error_message=(
                            f"{field_name} must be at most "
                            f"{field_schema.maximum}"
                        )
                    )
                )
        
        # Enum validation
        if field_schema.enum_values:
            rules.append(
                ValidationRule(
                    field_name=field_name,
                    rule_type='enum',
                    value=field_schema.enum_values,
                    error_message=(
                        f"{field_name} must be one of: "
                        f"{', '.join(map(str, field_schema.enum_values))}"
                    )
                )
            )
        
        return rules

    def _detect_conditional_fields(
        self,
        parsed_har: ParsedHAR,
        inferred_api: InferredAPI
    ) -> Dict[str, List[ConditionalField]]:
        """
        Detect fields that appear conditionally
        
        Args:
            parsed_har: Parsed HAR data
            inferred_api: Inferred API structure
            
        Returns:
            Dict mapping endpoints to conditional fields
        """
        conditional_fields = {}
        
        # Group calls by endpoint pattern
        for pattern, calls in parsed_har.api_patterns.items():
            conditionals = []
            
            # Collect all response fields across calls
            field_appearances = defaultdict(list)
            
            for call in calls:
                if call.response.body:
                    fields = self._get_all_fields(call.response.body)
                    for field in fields:
                        field_appearances[field].append(call)
            
            # Find fields that don't appear in all responses
            total_calls = len(calls)
            for field, appearances in field_appearances.items():
                appearance_rate = len(appearances) / total_calls
                
                # If field appears in 20-80% of responses,
                # it's likely conditional
                if 0.2 <= appearance_rate <= 0.8:
                    conditional = ConditionalField(
                        field_name=field,
                        condition=(
                            f"appears in {appearance_rate:.0%} "
                            f"of responses"
                        )
                    )
                    conditionals.append(conditional)
            
            if conditionals:
                conditional_fields[pattern] = conditionals
        
        return conditional_fields

    def _get_all_fields(
        self,
        obj: Any,
        prefix: str = ""
    ) -> Set[str]:
        """Recursively get all field names from object"""
        fields = set()
        
        if isinstance(obj, dict):
            for key, value in obj.items():
                full_key = f"{prefix}.{key}" if prefix else key
                fields.add(full_key)
                
                if isinstance(value, (dict, list)):
                    fields.update(
                        self._get_all_fields(value, full_key)
                    )
        elif isinstance(obj, list) and obj:
            if isinstance(obj[0], (dict, list)):
                fields.update(self._get_all_fields(obj[0], prefix))
        
        return fields

    def _detect_permission_rules(
        self,
        parsed_har: ParsedHAR
    ) -> List[PermissionRule]:
        """
        Detect permission-based access patterns
        
        Args:
            parsed_har: Parsed HAR data
            
        Returns:
            List of permission rules
        """
        permission_rules = []
        
        # Look for authorization patterns
        for pattern, calls in parsed_har.api_patterns.items():
            # Check for 401/403 responses
            has_auth_errors = any(
                call.response.status in [401, 403]
                for call in calls
            )
            
            if has_auth_errors:
                # Extract resource and action
                parts = pattern.strip('/').split('/')
                resource = parts[-1] if parts else 'unknown'
                
                methods = set(call.request.method for call in calls)
                
                for method in methods:
                    action = self._method_to_action(method)
                    
                    rule = PermissionRule(
                        resource=resource,
                        action=action,
                        condition="Requires authentication"
                    )
                    permission_rules.append(rule)
        
        return permission_rules

    def _method_to_action(self, method: str) -> str:
        """Convert HTTP method to action name"""
        mapping = {
            'GET': 'read',
            'POST': 'create',
            'PUT': 'update',
            'PATCH': 'update',
            'DELETE': 'delete'
        }
        return mapping.get(method, method.lower())

    def _detect_business_rules(
        self,
        parsed_har: ParsedHAR,
        inferred_api: InferredAPI
    ) -> List[BusinessRule]:
        """
        Detect generic business rules
        
        Args:
            parsed_har: Parsed HAR data
            inferred_api: Inferred API structure
            
        Returns:
            List of business rules
        """
        business_rules = []
        
        # Detect pagination patterns
        for pattern, calls in parsed_har.api_patterns.items():
            if self._has_pagination(calls):
                rule = BusinessRule(
                    rule_id=f"pagination_{pattern}",
                    description="Endpoint supports pagination",
                    rule_type="pagination",
                    parameters={
                        'default_limit': 20,
                        'max_limit': 100
                    }
                )
                business_rules.append(rule)
        
        # Detect sorting patterns
        for pattern, calls in parsed_har.api_patterns.items():
            sort_fields = self._detect_sorting(calls)
            if sort_fields:
                rule = BusinessRule(
                    rule_id=f"sorting_{pattern}",
                    description="Endpoint supports sorting",
                    rule_type="sorting",
                    parameters={'fields': sort_fields}
                )
                business_rules.append(rule)
        
        # Detect filtering patterns
        for pattern, calls in parsed_har.api_patterns.items():
            filter_fields = self._detect_filtering(calls)
            if filter_fields:
                rule = BusinessRule(
                    rule_id=f"filtering_{pattern}",
                    description="Endpoint supports filtering",
                    rule_type="filtering",
                    parameters={'fields': filter_fields}
                )
                business_rules.append(rule)
        
        return business_rules

    def _has_pagination(self, calls: List[APICall]) -> bool:
        """Check if calls show pagination pattern"""
        pagination_params = ['limit', 'offset', 'page', 'per_page']
        
        for call in calls:
            params = {
                p.name.lower() for p in call.request.query_params
            }
            if any(p in params for p in pagination_params):
                return True
        
        return False

    def _detect_sorting(
        self,
        calls: List[APICall]
    ) -> List[str]:
        """Detect sorting parameters"""
        sort_params = set()
        sort_keywords = ['sort', 'order', 'order_by', 'sort_by']
        
        for call in calls:
            for param in call.request.query_params:
                if any(keyword in param.name.lower() 
                       for keyword in sort_keywords):
                    sort_params.add(param.name)
        
        return list(sort_params)

    def _detect_filtering(
        self,
        calls: List[APICall]
    ) -> List[str]:
        """Detect filtering parameters"""
        filter_params = set()
        
        for call in calls:
            for param in call.request.query_params:
                # Skip pagination and sorting params
                if param.name.lower() not in [
                    'limit', 'offset', 'page', 'per_page',
                    'sort', 'order', 'order_by', 'sort_by'
                ]:
                    filter_params.add(param.name)
        
        return list(filter_params)

    def _detect_state_machines(
        self,
        inferred_api: InferredAPI
    ) -> Dict[str, List[str]]:
        """
        Detect state machine patterns (e.g., status fields)
        
        Args:
            inferred_api: Inferred API structure
            
        Returns:
            Dict mapping resources to their possible states
        """
        state_machines = {}
        
        # Look for fields with enum values that represent states
        state_keywords = ['status', 'state', 'stage', 'phase']
        
        for key, endpoint in inferred_api.endpoints.items():
            # Check response schemas
            if 200 in endpoint.response_schemas:
                response = endpoint.response_schemas[200]
                if response.body:
                    for field_name, field_schema in \
                            response.body.items():
                        if any(
                            keyword in field_name.lower()
                            for keyword in state_keywords
                        ):
                            if field_schema.enum_values:
                                resource = endpoint.tags[0] \
                                    if endpoint.tags else 'default'
                                state_machines[resource] = \
                                    field_schema.enum_values
        
        return state_machines

    def get_logic_summary(
        self,
        logic: DetectedBusinessLogic
    ) -> Dict[str, Any]:
        """
        Generate summary of detected business logic
        
        Args:
            logic: Detected business logic
            
        Returns:
            Summary dictionary
        """
        return {
            'validation_rules': sum(
                len(v) for v in logic.validation_rules.values()
            ),
            'conditional_fields': sum(
                len(v) for v in logic.conditional_fields.values()
            ),
            'permission_rules': len(logic.permission_rules),
            'business_rules': len(logic.business_rules),
            'state_machines': len(logic.state_machines)
        }

