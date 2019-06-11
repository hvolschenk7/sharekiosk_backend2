from decimal import Decimal

from atrade_backend.core import utils
from atrade_backend.registry.models import Transaction, Holdings
from atrade_backend.market.models import MarketData, Security


def get_securities_summary(account_id, start_date, end_date):
    traded_to_opening = Transaction.get_trade_quantities_to_date(account_id, start_date)
    traded_to_closing = Transaction.get_trade_quantities_to_date(account_id, end_date)

    opening_balances = Holdings.get_opening_holdings_balances(account_id)

    securities_summary = {}

    for security_id, opening_balance in opening_balances.items():
        prices = (
            MarketData.objects.filter(security_id=security_id, date__lte=end_date)
            .order_by("-date")
            .values_list("closing_price", flat=True)
        )

        closing_price = prices.first() or Decimal(0.00)
        opening_price = prices.filter(date__lte=start_date).first() or Decimal(0.00)

        if opening_price is None:
            # No price information for statement start period - use oldest available
            opening_price = prices.last()

        opening_quantity = utils.round_decimal(
            opening_balance + traded_to_opening.get(security_id, Decimal(0.00)),
            decimals=0,
        )

        closing_quantity = utils.round_decimal(
            opening_balance
            + traded_to_opening.get(security_id, Decimal(0.00))
            + traded_to_closing.get(security_id, Decimal(0.00)),
            decimals=0,
        )

        opening_price = utils.round_decimal(opening_price / 100)
        closing_price = utils.round_decimal(closing_price / 100)

        securities_summary[security_id] = {
            "description": Security.objects.values_list("security_desc", flat=True).get(
                id=security_id
            ),
            "opening_quantity": opening_quantity,
            "opening_price": opening_price,
            "opening_market_value": utils.round_decimal(
                opening_price * opening_quantity
            ),
            "closing_quantity": closing_quantity,
            "closing_price": closing_price,
            "closing_market_value": utils.round_decimal(
                closing_price * closing_quantity
            ),
        }

    return securities_summary


def get_cash_transactions(
    account_id, start_date, end_date, opening_balance=Decimal(0.00)
):
    if opening_balance is None:
        opening_balance = Decimal(0.00)

    all_transactions = (
        Transaction.objects.filter(
            account_id=account_id, date__gte=start_date, date__lte=end_date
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


def get_security_transactions(account_id, start_date, end_date, securities_summary):

    ids = {
        id_: Security.objects.values_list("security_desc", flat=True).get(id=id_)
        for id_ in securities_summary.keys()
    }

    all_transactions = (
        Transaction.objects.filter(
            account_id=account_id,
            date__gte=start_date,
            date__lte=end_date,
            symbol__in=ids.values(),
        )
        .order_by("date")
        .values("date", "symbol", "description", "price", "quantity")
    )

    security_transactions = []

    for id_, security in securities_summary.items():
        symbol = ids[id_]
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
