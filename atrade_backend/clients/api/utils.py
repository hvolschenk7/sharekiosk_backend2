from decimal import Decimal
import datetime

from atrade_backend.core import utils
from atrade_backend.registry.models import Transaction, Holdings
from atrade_backend.market.models import MarketData, Security
from django.db.models import Sum


def get_securities_summary(client_id, start_date, end_date):
    securities = (
        Transaction.objects.filter(client_id=client_id)
        .exclude(symbol=Transaction.CASH_SYMBOL)
        .values("symbol", "registry_security_id")
    )

    all_securities = securities.annotate(quantity=Sum("quantity"))

    opening_securities = securities.filter(date__lt=start_date).annotate(
        opening_quantity=Sum("quantity")
    )

    closing_securities = securities.filter(date__lt=end_date).annotate(
        closing_quantity=Sum("quantity")
    )

    holdings = Holdings.objects.filter(
        client_id=client_id,
        registry_security_id__in=all_securities.values_list(
            "registry_security_id", flat=True
        ),
    ).values("security_balance")

    securities_summary = {}

    for security in closing_securities:
        security_id = Security.objects.values_list("id", flat=True).get(
            security_desc=security["symbol"]
        )

        prices = (
            MarketData.objects.filter(security_id=security_id, date__lte=end_date)
            .order_by("-date")
            .values_list("closing_price", flat=True)
        )

        closing_price = prices.first()
        opening_price = prices.filter(date__lt=start_date).first()
        if opening_price is None:
            # No price information for statement start period - use oldest available
            opening_price = prices.last()

        # Unsure if this is the best way to compare the dates
        today = datetime.datetime.today()
        today = datetime.datetime(today.year, today.month, today.day)

        closing_quantity = utils.round_decimal(security["closing_quantity"], decimals=0)

        try:
            # Initial securities = current holdings less the aggregate of all transactions
            holdings = holdings.get(
                registry_security_id=security["registry_security_id"]
            )["security_balance"]

            initial_securities = (
                holdings - all_securities.get(symbol=security["symbol"])["quantity"]
            )

            closing_quantity = closing_quantity + initial_securities

            if today == end_date:
                if closing_quantity != holdings:
                    raise ValueError(
                        "Closing quantity is not equal to the holdings - there is likely an integrity error in the Transactions."
                    )

        except Holdings.DoesNotExist:
            initial_securities = Decimal(0.00)

        if initial_securities < 0:
            raise ValueError(
                "Closing quantity is not equal to the holdings - there is likely an integrity error in the Transactions."
            )

        try:
            security["opening_quantity"] = utils.round_decimal(
                initial_securities
                + opening_securities.get(symbol=security["symbol"])["opening_quantity"],
                decimals=0,
            )
        except Transaction.DoesNotExist:
            security["opening_quantity"] = initial_securities

        security["opening_price"] = utils.round_decimal(opening_price / 100)
        security["opening_market_value"] = utils.round_decimal(
            security["opening_price"] * security["opening_quantity"]
        )

        security["closing_quantity"] = closing_quantity

        security["closing_price"] = utils.round_decimal(closing_price / 100)
        security["closing_market_value"] = utils.round_decimal(
            security["closing_price"] * security["closing_quantity"]
        )

        securities_summary[security_id] = security

    return securities_summary


def get_cash_transactions(
    client_id, start_date, end_date, opening_balance=Decimal(0.00)
):
    if opening_balance is None:
        opening_balance = Decimal(0.00)

    all_transactions = (
        Transaction.objects.filter(
            client_id=client_id, date__gte=start_date, date__lte=end_date
        )
        .order_by("date")
        .values("date", "symbol", "description", "price", "quantity", "trade_id")
    )

    cash_transactions = all_transactions.filter(symbol=Transaction.CASH_SYMBOL)

    balance = opening_balance

    for cash_transaction in cash_transactions:
        balance += cash_transaction["quantity"]
        cash_transaction["balance"] = utils.round_decimal(balance)

        description = cash_transaction["description"].lower()
        if description == "vat":
            # Fix stupid registry label while we are here
            cash_transaction["description"] = description.upper()

        elif any(
            security_transaction in description
            for security_transaction in ["purchase", "sale"]
        ):
            symbol = (
                all_transactions.values_list("symbol", flat=True)
                .filter(trade_id=cash_transaction["trade_id"])
                .exclude(symbol=Transaction.CASH_SYMBOL)
                .first()
            )

            cash_transaction[
                "description"
            ] = f"{cash_transaction['description']} - {symbol}"

    return cash_transactions


def get_security_transactions(client_id, start_date, end_date, securities_summary):

    symbols = [security["symbol"] for security in securities_summary.values()]

    all_transactions = (
        Transaction.objects.filter(
            client_id=client_id,
            date__gte=start_date,
            date__lte=end_date,
            symbol__in=symbols,
        )
        .order_by("date")
        .values("date", "symbol", "description", "price", "quantity")
    )

    security_transactions = []
    for id_, security in securities_summary.items():
        symbol = security["symbol"]
        transactions = [
            transaction
            for transaction in all_transactions
            if transaction["symbol"] == symbol
        ]

        balance = securities_summary[id_]["opening_quantity"]
        for transaction in transactions:
            balance = balance + transaction["quantity"]
            transaction["balance"] = balance
            transaction["value"] = transaction["quantity"] * transaction["price"]

        security_transactions.append({"symbol": symbol, "transactions": transactions})

    return security_transactions
