"""
QuickBooks Online API Client
Handles authenticated API requests with automatic token refresh
"""
import requests
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from django.utils import timezone

from .models import QuickBooksConnection, QuickBooksAPILog
from .oauth_client import QBOAuthClient
from .oauth_config import QBOAuthConfig

logger = logging.getLogger(__name__)


class QuickBooksAPIClient:
    """QuickBooks Online API client with automatic token management"""
    
    def __init__(self, connection: QuickBooksConnection):
        self.connection = connection
        self.oauth_client = QBOAuthClient()
        self.base_url = QBOAuthConfig.get_base_url()
        self.api_version = "v3"
        
    def _get_headers(self, access_token: str) -> Dict[str, str]:
        """Get headers for QB API requests"""
        return {
            'Authorization': f'Bearer {access_token}',
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
    
    def _log_api_call(self, endpoint: str, method: str, status_code: int, 
                     request_data: str = "", response_data: str = "", 
                     error_message: str = "", response_time_ms: int = None):
        """Log API call for debugging and monitoring"""
        try:
            QuickBooksAPILog.objects.create(
                connection=self.connection,
                endpoint=endpoint,
                method=method,
                request_data=request_data,
                status_code=status_code,
                response_data=response_data[:5000],  # Limit response data size
                error_message=error_message,
                response_time_ms=response_time_ms
            )
        except Exception as e:
            logger.warning(f"Failed to log API call: {str(e)}")
    
    def _make_request(self, endpoint: str, method: str = 'GET', 
                     params: Dict = None, data: Dict = None) -> Dict:
        """
        Make authenticated request to QB API with automatic token refresh
        
        Args:
            endpoint: API endpoint (without base URL)
            method: HTTP method
            params: Query parameters
            data: Request body data
            
        Returns:
            API response as dictionary
            
        Raises:
            Exception: If request fails after token refresh attempt
        """
        url = f"{self.base_url}/{self.api_version}/company/{self.connection.company_id}/{endpoint}"
        
        # Get valid access token (will refresh if needed)
        try:
            access_token = self.oauth_client.get_valid_access_token(self.connection)
        except Exception as e:
            logger.error(f"Failed to get valid access token: {str(e)}")
            raise Exception("Authentication failed. Please reconnect to QuickBooks.")
        
        headers = self._get_headers(access_token)
        
        # Prepare request data
        request_data_str = json.dumps(data) if data else ""
        start_time = timezone.now()
        
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=data,
                timeout=30
            )
            
            # Calculate response time
            response_time_ms = int((timezone.now() - start_time).total_seconds() * 1000)
            
            # Log the API call
            self._log_api_call(
                endpoint=endpoint,
                method=method,
                status_code=response.status_code,
                request_data=request_data_str,
                response_data=response.text,
                response_time_ms=response_time_ms
            )
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP {response.status_code}: {response.text}"
            logger.error(f"QB API HTTP error: {error_msg}")
            
            # Log the failed request
            self._log_api_call(
                endpoint=endpoint,
                method=method,
                status_code=response.status_code,
                request_data=request_data_str,
                error_message=error_msg,
                response_time_ms=int((timezone.now() - start_time).total_seconds() * 1000)
            )
            
            raise Exception(f"QuickBooks API error: {error_msg}")
            
        except requests.exceptions.RequestException as e:
            error_msg = f"Request failed: {str(e)}"
            logger.error(f"QB API request error: {error_msg}")
            
            # Log the failed request
            self._log_api_call(
                endpoint=endpoint,
                method=method,
                status_code=0,
                request_data=request_data_str,
                error_message=error_msg,
                response_time_ms=int((timezone.now() - start_time).total_seconds() * 1000)
            )
            
            raise Exception(f"Network error: {error_msg}")
    
    def query(self, entity: str, query_string: str = None) -> List[Dict]:
        """
        Execute QB API query
        
        Args:
            entity: Entity type (Account, Customer, etc.)
            query_string: SQL-like query string
            
        Returns:
            List of entity records
        """
        endpoint = "query"
        params = {}
        
        if query_string:
            params['query'] = query_string
        else:
            params['query'] = f"SELECT * FROM {entity}"
        
        response = self._make_request(endpoint, params=params)
        query_response = response.get('QueryResponse', {})
        
        return query_response.get(entity, [])
    
    def get_company_info(self) -> Dict:
        """Get company information"""
        try:
            companies = self.query('CompanyInfo')
            return companies[0] if companies else {}
        except Exception as e:
            logger.error(f"Failed to get company info: {str(e)}")
            return {}
    
    def get_accounts(self, account_type: str = None, active_only: bool = True) -> List[Dict]:
        """
        Get chart of accounts
        
        Args:
            account_type: Filter by account type (Bank, Expense, Income, etc.)
            active_only: Only return active accounts
            
        Returns:
            List of account records
        """
        query = "SELECT * FROM Account"
        conditions = []
        
        if account_type:
            conditions.append(f"AccountType = '{account_type}'")
        if active_only:
            conditions.append("Active = true")
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        return self.query('Account', query)
    
    def get_account_by_id(self, account_id: str) -> Optional[Dict]:
        """Get specific account by ID"""
        accounts = self.query('Account', f"SELECT * FROM Account WHERE Id = '{account_id}'")
        return accounts[0] if accounts else None
    
    def get_account_by_name(self, account_name: str, account_type: str = None) -> List[Dict]:
        """Get accounts by name (partial match)"""
        query = f"SELECT * FROM Account WHERE Name LIKE '%{account_name}%'"
        if account_type:
            query += f" AND AccountType = '{account_type}'"
        
        return self.query('Account', query)
    
    def get_recent_transactions(self, limit: int = 10, transaction_types: List[str] = None) -> List[Dict]:
        """
        Get recent transactions across multiple entity types
        
        Args:
            limit: Maximum number of transactions per type
            transaction_types: List of transaction types to include
            
        Returns:
            List of transaction records with type information
        """
        if transaction_types is None:
            transaction_types = ['Invoice', 'Payment', 'Bill', 'Purchase', 'SalesReceipt']
        
        all_transactions = []
        
        for txn_type in transaction_types:
            try:
                query = f"SELECT * FROM {txn_type} ORDERBY TxnDate DESC MAXRESULTS {limit}"
                transactions = self.query(txn_type, query)
                
                # Add transaction type to each record
                for txn in transactions:
                    txn['TransactionType'] = txn_type
                    all_transactions.append(txn)
                    
            except Exception as e:
                logger.warning(f"Failed to fetch {txn_type} transactions: {str(e)}")
                continue
        
        # Sort by date and return top results
        all_transactions.sort(
            key=lambda x: x.get('TxnDate', ''), 
            reverse=True
        )
        
        return all_transactions[:limit]
    
    def get_customers(self, active_only: bool = True, search_term: str = None) -> List[Dict]:
        """Get customer list"""
        query = "SELECT * FROM Customer"
        conditions = []
        
        if active_only:
            conditions.append("Active = true")
        if search_term:
            conditions.append(f"Name LIKE '%{search_term}%'")
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        return self.query('Customer', query)
    
    def get_vendors(self, active_only: bool = True, search_term: str = None) -> List[Dict]:
        """Get vendor list"""
        query = "SELECT * FROM Vendor"
        conditions = []
        
        if active_only:
            conditions.append("Active = true")
        if search_term:
            conditions.append(f"Name LIKE '%{search_term}%'")
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        return self.query('Vendor', query)
    
    def get_items(self, item_type: str = None, active_only: bool = True) -> List[Dict]:
        """Get items/products/services"""
        query = "SELECT * FROM Item"
        conditions = []
        
        if item_type:
            conditions.append(f"Type = '{item_type}'")
        if active_only:
            conditions.append("Active = true")
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        return self.query('Item', query)
    
    def get_invoices(self, limit: int = 20, customer_id: str = None) -> List[Dict]:
        """Get invoices"""
        query = f"SELECT * FROM Invoice"
        
        if customer_id:
            query += f" WHERE CustomerRef = '{customer_id}'"
        
        query += f" ORDERBY TxnDate DESC MAXRESULTS {limit}"
        
        return self.query('Invoice', query)
    
    def get_bills(self, limit: int = 20, vendor_id: str = None) -> List[Dict]:
        """Get bills"""
        query = f"SELECT * FROM Bill"
        
        if vendor_id:
            query += f" WHERE VendorRef = '{vendor_id}'"
        
        query += f" ORDERBY TxnDate DESC MAXRESULTS {limit}"
        
        return self.query('Bill', query)
    
    def get_payments(self, limit: int = 20, customer_id: str = None) -> List[Dict]:
        """Get payments"""
        query = f"SELECT * FROM Payment"
        
        if customer_id:
            query += f" WHERE CustomerRef = '{customer_id}'"
        
        query += f" ORDERBY TxnDate DESC MAXRESULTS {limit}"
        
        return self.query('Payment', query)
    
    def search_entities(self, entity_type: str, search_term: str, limit: int = 10) -> List[Dict]:
        """
        Search entities by name or other text fields
        
        Args:
            entity_type: Type of entity to search
            search_term: Search term
            limit: Maximum results
            
        Returns:
            List of matching entities
        """
        # Common searchable fields by entity type
        search_fields = {
            'Customer': ['Name', 'CompanyName'],
            'Vendor': ['Name', 'CompanyName'],
            'Account': ['Name'],
            'Item': ['Name', 'Description'],
            'Invoice': ['DocNumber'],
            'Bill': ['DocNumber'],
            'Payment': ['PaymentRefNum']
        }
        
        fields = search_fields.get(entity_type, ['Name'])
        
        # Build search conditions
        conditions = []
        for field in fields:
            conditions.append(f"{field} LIKE '%{search_term}%'")
        
        query = f"SELECT * FROM {entity_type} WHERE {' OR '.join(conditions)} MAXRESULTS {limit}"
        
        return self.query(entity_type, query)
