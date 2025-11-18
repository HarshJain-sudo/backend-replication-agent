"""
HAR File Parser

Extracts and structures API calls from HAR (HTTP Archive) files.
Identifies patterns across requests and responses.
"""

import json
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field
from urllib.parse import urlparse, parse_qs
from loguru import logger


@dataclass
class HTTPHeader:
    """Represents an HTTP header"""
    name: str
    value: str


@dataclass
class QueryParam:
    """Represents a URL query parameter"""
    name: str
    value: str


@dataclass
class RequestData:
    """Structured representation of an HTTP request"""
    method: str
    url: str
    path: str
    query_params: List[QueryParam] = field(default_factory=list)
    headers: List[HTTPHeader] = field(default_factory=list)
    body: Optional[Dict[str, Any]] = None
    body_raw: Optional[str] = None
    content_type: Optional[str] = None


@dataclass
class ResponseData:
    """Structured representation of an HTTP response"""
    status: int
    status_text: str
    headers: List[HTTPHeader] = field(default_factory=list)
    body: Optional[Dict[str, Any]] = None
    body_raw: Optional[str] = None
    content_type: Optional[str] = None


@dataclass
class APICall:
    """Complete API call with request and response"""
    request: RequestData
    response: ResponseData
    timestamp: str
    time: float  # milliseconds
    server_ip: Optional[str] = None


@dataclass
class ParsedHAR:
    """Complete parsed HAR structure"""
    api_calls: List[APICall] = field(default_factory=list)
    base_urls: Set[str] = field(default_factory=set)
    endpoints: Set[str] = field(default_factory=set)
    api_patterns: Dict[str, List[APICall]] = field(default_factory=dict)


class HARParser:
    """
    Parses HAR files and extracts structured API information
    """

    def __init__(self, verbose: bool = False):
        """
        Initialize HAR parser
        
        Args:
            verbose: Enable verbose logging
        """
        self.verbose = verbose
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Configure logging based on verbosity"""
        if self.verbose:
            logger.add(
                "har_parser.log",
                rotation="10 MB",
                level="DEBUG"
            )

    def parse_har_file(self, har_file_path: str) -> ParsedHAR:
        """
        Parse HAR file and extract all API calls
        
        Args:
            har_file_path: Path to HAR file
            
        Returns:
            ParsedHAR object with structured data
            
        Raises:
            FileNotFoundError: If HAR file doesn't exist
            ValueError: If HAR file is invalid
        """
        logger.info(f"Parsing HAR file: {har_file_path}")
        
        try:
            with open(har_file_path, 'r', encoding='utf-8') as f:
                har_data = json.load(f)
        except FileNotFoundError:
            logger.error(f"HAR file not found: {har_file_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in HAR file: {e}")
            raise ValueError(f"Invalid HAR file format: {e}")
        
        return self._parse_har_data(har_data)

    def _parse_har_data(self, har_data: Dict[str, Any]) -> ParsedHAR:
        """
        Parse HAR data structure
        
        Args:
            har_data: Loaded HAR JSON data
            
        Returns:
            ParsedHAR object
        """
        parsed_har = ParsedHAR()
        
        # Validate HAR structure
        if 'log' not in har_data:
            raise ValueError("Invalid HAR format: missing 'log' key")
        
        log_data = har_data['log']
        entries = log_data.get('entries', [])
        
        logger.info(f"Found {len(entries)} entries in HAR file")
        
        for entry in entries:
            try:
                api_call = self._parse_entry(entry)
                if api_call and self._is_api_call(api_call):
                    parsed_har.api_calls.append(api_call)
                    
                    # Extract base URL
                    parsed_url = urlparse(api_call.request.url)
                    base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
                    parsed_har.base_urls.add(base_url)
                    
                    # Extract endpoint path
                    parsed_har.endpoints.add(api_call.request.path)
                    
                    # Group by endpoint pattern
                    pattern = self._extract_pattern(
                        api_call.request.path
                    )
                    if pattern not in parsed_har.api_patterns:
                        parsed_har.api_patterns[pattern] = []
                    parsed_har.api_patterns[pattern].append(api_call)
                    
            except Exception as e:
                logger.warning(f"Failed to parse entry: {e}")
                continue
        
        logger.info(
            f"Parsed {len(parsed_har.api_calls)} API calls, "
            f"{len(parsed_har.endpoints)} unique endpoints"
        )
        
        return parsed_har

    def _parse_entry(self, entry: Dict[str, Any]) -> Optional[APICall]:
        """
        Parse a single HAR entry
        
        Args:
            entry: HAR entry dict
            
        Returns:
            APICall object or None
        """
        try:
            request = self._parse_request(entry.get('request', {}))
            response = self._parse_response(entry.get('response', {}))
            
            return APICall(
                request=request,
                response=response,
                timestamp=entry.get('startedDateTime', ''),
                time=entry.get('time', 0),
                server_ip=entry.get('serverIPAddress')
            )
        except Exception as e:
            logger.debug(f"Error parsing entry: {e}")
            return None

    def _parse_request(
        self,
        request_data: Dict[str, Any]
    ) -> RequestData:
        """Parse request data from HAR entry"""
        url = request_data.get('url', '')
        parsed_url = urlparse(url)
        
        # Parse query parameters
        query_params = []
        query_string = parse_qs(parsed_url.query)
        for name, values in query_string.items():
            for value in values:
                query_params.append(QueryParam(name=name, value=value))
        
        # Parse headers
        headers = [
            HTTPHeader(name=h.get('name', ''), value=h.get('value', ''))
            for h in request_data.get('headers', [])
        ]
        
        # Parse body
        body = None
        body_raw = None
        post_data = request_data.get('postData', {})
        if post_data:
            body_raw = post_data.get('text', '')
            mime_type = post_data.get('mimeType', '')
            
            if 'json' in mime_type and body_raw:
                try:
                    body = json.loads(body_raw)
                except json.JSONDecodeError:
                    pass
        
        # Get content type
        content_type = None
        for header in headers:
            if header.name.lower() == 'content-type':
                content_type = header.value
                break
        
        return RequestData(
            method=request_data.get('method', 'GET'),
            url=url,
            path=parsed_url.path,
            query_params=query_params,
            headers=headers,
            body=body,
            body_raw=body_raw,
            content_type=content_type
        )

    def _parse_response(
        self,
        response_data: Dict[str, Any]
    ) -> ResponseData:
        """Parse response data from HAR entry"""
        # Parse headers
        headers = [
            HTTPHeader(name=h.get('name', ''), value=h.get('value', ''))
            for h in response_data.get('headers', [])
        ]
        
        # Parse body
        body = None
        body_raw = None
        content = response_data.get('content', {})
        if content:
            body_raw = content.get('text', '')
            mime_type = content.get('mimeType', '')
            
            if 'json' in mime_type and body_raw:
                try:
                    body = json.loads(body_raw)
                except json.JSONDecodeError:
                    pass
        
        # Get content type
        content_type = None
        for header in headers:
            if header.name.lower() == 'content-type':
                content_type = header.value
                break
        
        return ResponseData(
            status=response_data.get('status', 0),
            status_text=response_data.get('statusText', ''),
            headers=headers,
            body=body,
            body_raw=body_raw,
            content_type=content_type
        )

    def _is_api_call(self, api_call: APICall) -> bool:
        """
        Determine if this is an API call (vs static asset)
        
        Args:
            api_call: APICall to check
            
        Returns:
            True if this is an API call
        """
        # Filter out static assets
        static_extensions = {
            '.js', '.css', '.png', '.jpg', '.jpeg', '.gif',
            '.svg', '.woff', '.woff2', '.ttf', '.ico', '.map'
        }
        
        path = api_call.request.path.lower()
        for ext in static_extensions:
            if path.endswith(ext):
                return False
        
        # Check content type
        content_type = api_call.response.content_type or ''
        if any(x in content_type.lower() for x in [
            'json', 'xml', 'text/plain'
        ]):
            return True
        
        # Check for API-like paths
        api_indicators = ['/api/', '/v1/', '/v2/', '/graphql', '/rest']
        if any(indicator in path for indicator in api_indicators):
            return True
        
        # Check if response has JSON body
        if api_call.response.body is not None:
            return True
        
        return False

    def _extract_pattern(self, path: str) -> str:
        """
        Extract URL pattern by replacing IDs with placeholders
        
        Args:
            path: URL path
            
        Returns:
            Pattern string
        """
        import re
        
        # Replace UUIDs
        path = re.sub(
            r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-'
            r'[0-9a-f]{4}-[0-9a-f]{12}',
            '{id}',
            path,
            flags=re.IGNORECASE
        )
        
        # Replace numeric IDs
        path = re.sub(r'/\d+/', '/{id}/', path)
        path = re.sub(r'/\d+$', '/{id}', path)
        
        # Replace alphanumeric IDs (longer than 8 chars)
        path = re.sub(r'/[a-zA-Z0-9]{8,}/', '/{id}/', path)
        
        return path

    def get_endpoints_summary(
        self,
        parsed_har: ParsedHAR
    ) -> Dict[str, Any]:
        """
        Generate summary of discovered endpoints
        
        Args:
            parsed_har: Parsed HAR data
            
        Returns:
            Summary dictionary
        """
        summary = {
            'total_calls': len(parsed_har.api_calls),
            'unique_endpoints': len(parsed_har.endpoints),
            'base_urls': list(parsed_har.base_urls),
            'patterns': {}
        }
        
        for pattern, calls in parsed_har.api_patterns.items():
            methods = set(call.request.method for call in calls)
            status_codes = set(
                call.response.status for call in calls
            )
            
            summary['patterns'][pattern] = {
                'count': len(calls),
                'methods': list(methods),
                'status_codes': list(status_codes)
            }
        
        return summary

