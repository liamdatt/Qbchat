from langchain.tools import BaseTool
from typing import Type, Optional
from pydantic import BaseModel, Field, ConfigDict
from .qb_client import QuickBooksAPIClient
import json

def format_json_output(data):
    """Formats JSON data for readable output."""
    return json.dumps(data, indent=2)

class GetAccountBalanceInput(BaseModel):
    account_name: str = Field(description="The exact name of the QuickBooks account to get the balance for.")

class GetAccountBalanceTool(BaseTool):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    name: str = "get_account_balance"
    description: str = (
        "Useful for getting the current balance of a specific QuickBooks account. "
        "You must provide the exact account name."
    )
    args_schema: Type[BaseModel] = GetAccountBalanceInput
    qb_client: QuickBooksAPIClient

    def _run(self, account_name: str) -> str:
        try:
            accounts = self.qb_client.get_account_by_name(account_name)
            if not accounts:
                return f"Error: No account found with the name '{account_name}'. Try listing accounts to see available names."
            if len(accounts) > 1:
                account_names = [acc.get('Name') for acc in accounts]
                return f"Ambiguous name: Found multiple accounts matching '{account_name}': {', '.join(account_names)}. Please provide a more specific, exact name."
            
            # Correctly access the single account from the list
            account = accounts[0]
            balance = account.get('CurrentBalanceWithSubAccounts', 0)
            acc_type = account.get('AccountType', 'N/A')
            
            # Use the verified account object for the name
            return f"The current balance for account '{account.get('Name')}' ({acc_type}) is ${balance:,.2f}."
        except Exception as e:
            return f"An error occurred while fetching account balance: {e}"

class ListAccountsInput(BaseModel):
    account_type: Optional[str] = Field(None, description="Optional. The type of accounts to list (e.g., 'Bank', 'Credit Card', 'Accounts Receivable').")

class ListAccountsTool(BaseTool):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    name: str = "list_accounts"
    description: str = (
        "Useful for listing all available financial accounts in QuickBooks. "
        "Can be filtered by account type."
    )
    args_schema: Type[BaseModel] = ListAccountsInput
    qb_client: QuickBooksAPIClient

    def _run(self, account_type: Optional[str] = None) -> str:
        try:
            accounts = self.qb_client.get_accounts(account_type=account_type)
            if not accounts:
                return "No accounts found."
            
            formatted_accounts = [
                {
                    "Name": acc.get("Name"),
                    "AccountType": acc.get("AccountType"),
                    "Balance": acc.get("CurrentBalanceWithSubAccounts", 0)
                }
                for acc in accounts
            ]
            return format_json_output(formatted_accounts)
        except Exception as e:
            return f"An error occurred while listing accounts: {e}"

class GetRecentTransactionsInput(BaseModel):
    limit: int = Field(10, description="The number of recent transactions to retrieve. Defaults to 10.")

class GetRecentTransactionsTool(BaseTool):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    name: str = "get_recent_transactions"
    description: str = "Useful for fetching a list of the most recent financial transactions from QuickBooks."
    args_schema: Type[BaseModel] = GetRecentTransactionsInput
    qb_client: QuickBooksAPIClient

    def _run(self, limit: int = 10) -> str:
        try:
            transactions = self.qb_client.get_recent_transactions(limit=limit)
            if not transactions:
                return "No recent transactions found."

            formatted_transactions = [
                {
                    "Type": txn.get("TransactionType"),
                    "Date": txn.get("TxnDate"),
                    "Amount": txn.get("TotalAmt"),
                    "Entity": txn.get("CustomerRef", {}).get("name") or txn.get("VendorRef", {}).get("name"),
                }
                for txn in transactions
            ]
            return format_json_output(formatted_transactions)
        except Exception as e:
            return f"An error occurred while fetching recent transactions: {e}"

class SearchCustomersInput(BaseModel):
    search_term: str = Field(description="The name or part of the name of the customer to search for.")

class SearchCustomersTool(BaseTool):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    name: str = "search_customers"
    description: str = "Useful for searching for a specific customer by name."
    args_schema: Type[BaseModel] = SearchCustomersInput
    qb_client: QuickBooksAPIClient

    def _run(self, search_term: str) -> str:
        try:
            customers = self.qb_client.get_customers(search_term=search_term)
            if not customers:
                return f"No customers found matching '{search_term}'."

            formatted_customers = [
                {
                    "DisplayName": cust.get("DisplayName"),
                    "CompanyName": cust.get("CompanyName"),
                    "PrimaryPhone": cust.get("PrimaryPhone", {}).get("FreeFormNumber"),
                    "PrimaryEmail": cust.get("PrimaryEmailAddr", {}).get("Address"),
                    "Balance": cust.get("Balance", 0)
                }
                for cust in customers
            ]
            return format_json_output(formatted_customers)
        except Exception as e:
            return f"An error occurred while searching for customers: {e}"
