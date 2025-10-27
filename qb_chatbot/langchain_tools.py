from langchain.tools import BaseTool
from typing import Type, Optional, Tuple
from pydantic import BaseModel, Field, ConfigDict
from .qb_client import QuickBooksAPIClient
import json
import uuid
from pathlib import Path
import logging
from django.conf import settings


logger = logging.getLogger(__name__)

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


def _ensure_media_paths() -> Tuple[Path, str]:
    """Ensure MEDIA_ROOT and MEDIA_URL are available and return usable values."""
    media_root = getattr(settings, "MEDIA_ROOT", None)
    if not media_root:
        # Fall back to a local media directory inside the project if MEDIA_ROOT is unset
        media_root = Path(__file__).resolve().parents[1] / "media"
    media_root = Path(media_root)
    media_root.mkdir(parents=True, exist_ok=True)

    media_url = getattr(settings, "MEDIA_URL", "/media/") or "/media/"
    if not media_url.endswith("/"):
        media_url += "/"

    plots_dir = media_root / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    return plots_dir, media_url


def create_quickbooks_plot(plot_data_str: str) -> str:
    """Generate a plot image from JSON instructions and return its URL."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.ticker as mticker
    except ModuleNotFoundError:
        return "Error generating plot: Matplotlib is not installed on the server."

    try:
        plot_data = json.loads(plot_data_str)
    except json.JSONDecodeError as exc:
        return f"Error: Invalid JSON input for plot: {exc}"

    x_data = plot_data.get("x_data")
    y_data = plot_data.get("y_data")
    x_label = plot_data.get("x_label", "X-axis")
    y_label = plot_data.get("y_label", "Y-axis")
    title = plot_data.get("title", "QuickBooks Data Plot")
    plot_type = str(plot_data.get("plot_type", "line")).lower()
    color = plot_data.get("color")

    if x_data is None or y_data is None:
        return "Error: 'x_data' and 'y_data' are required for plotting."
    if len(x_data) == 0 or len(y_data) == 0:
        return "Error: 'x_data' and 'y_data' cannot be empty."
    if len(x_data) != len(y_data):
        return "Error: 'x_data' and 'y_data' must have the same length."

    fig = None
    try:
        fig, ax = plt.subplots(figsize=(12, 7))

        if plot_type == "bar":
            ax.bar(x_data, y_data, color=color)
        elif plot_type == "line":
            ax.plot(x_data, y_data, marker="o", color=color)
        else:
            plt.close(fig)
            return (
                f"Error: Unsupported plot_type '{plot_type}'. Use 'line' or 'bar'."
            )

        ax.set_xlabel(x_label)
        ax.set_ylabel(y_label)
        ax.set_title(title)
        plt.xticks(rotation=45, ha="right")
        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(
                lambda value, _: f"{int(value):,}" if isinstance(value, (int, float)) else value
            )
        )

        fig.tight_layout()

        plots_dir, media_url = _ensure_media_paths()

        filename = f"plot_{uuid.uuid4().hex}.png"
        filepath = plots_dir / filename

        fig.savefig(filepath)
        plt.close(fig)

        plot_url = f"{media_url}plots/{filename}".replace("\\", "/")
        return f"Plot generated at: {plot_url}"
    except Exception as exc:
        logger.exception("Error generating QuickBooks plot")
        if fig is not None:
            plt.close(fig)
        return f"Error generating plot: {exc}"


class QuickBooksPlottingTool(BaseTool):
    """Tool for generating QuickBooks-related plots stored in Django's media directory."""

    name: str = "generate_financial_plot"
    description: str = (
        "Use this tool to create a bar or line chart when a user requests a visual representation "
        "of QuickBooks data. The input must be a JSON string containing 'x_data', 'y_data', "
        "optional 'x_label', 'y_label', 'title', 'color', and optional 'plot_type' ('line' or 'bar'). "
        "The tool returns the URL of the generated plot image or an error message."
    )

    def _run(self, tool_input: str, run_manager=None) -> str:
        return create_quickbooks_plot(tool_input)

    async def _arun(self, tool_input: str, run_manager=None) -> str:
        return self._run(tool_input, run_manager)
