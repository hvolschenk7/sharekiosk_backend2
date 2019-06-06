from atrade_backend.registry.models import Transaction
from atrade_backend.market.models import MarketData
from django.db.models import Sum


def get_opening_balance(client, start_date, end_date):
    return Transaction.objects.filter(
        client_id=client.client_id, symbol="Cash Fund", date__lte=start_date
    ).aggregate(Sum("quantity"))["quantity__sum"]


def get_closing_balance(client, start_date, end_date):
    return Transaction.objects.filter(
        client_id=client.client_id, symbol="Cash Fund", date__lte=end_date
    ).aggregate(Sum("quantity"))["quantity__sum"]


def get_securities_summary(
    client, start_date, end_date, opening_balance, closing_balance
):
    opening_securities = (
        Transaction.objects.filter(client_id=client.client_id, date__lt=start_date)
        .exclude(symbol="Cash Fund")
        .values("symbol")
        .annotate(opening_quantity=Sum("quantity"))
    )

    closing_securities = (
        Transaction.objects.filter(client_id=client.client_id, date__lt=end_date)
        .exclude(symbol="Cash Fund")
        .values("symbol")
        .annotate(closing_quantity=Sum("quantity"))
    )

    securities_summary = {
        security["symbol"]: security for security in opening_securities
    }
    closing_securities = {
        security["symbol"]: security for security in closing_securities
    }

    for symbol, security in closing_securities.items():
        if symbol in securities_summary:
            securities_summary[symbol]["closing_quantity"] = security[
                "closing_quantity"
            ]
        else:
            securities_summary[symbol] = security
            securities_summary[symbol]["opening_quantity"] = 0

    for symbol, security in securities_summary.items():
        # securities_summary['opening_price'] =
        opening_price = (
            MarketData.objects.filter(
                security__security_desc=symbol, date__lt=start_date
            )
            .order_by("-date")
            .first()
        ).opening_price

        closing_price = (
            MarketData.objects.filter(
                security__security_desc=symbol, date__lte=end_date
            )
            .order_by("-date")
            .first()
        ).closing_price

        security["opening_price"] = opening_price / 100
        security["opening_market_value"] = (
            security["opening_price"] * security["opening_quantity"]
        )
        security["closing_price"] = closing_price / 100
        security["closing_market_value"] = (
            security["closing_price"] * security["closing_quantity"]
        )

    return securities_summary


def get_cash_transactions(client, start_date, end_date, opening_balance):
    cash_transactions = (
        Transaction.objects.filter(
            client_id=client.client_id,
            symbol="Cash Fund",
            date__gte=start_date,
            date__lte=end_date,
        )
        .order_by("date")
        .values("date", "description", "price", "quantity")
    )

    cash_transactions = list(cash_transactions)
    balance = opening_balance

    for cash_transaction in cash_transactions:
        balance += cash_transaction["quantity"]
        cash_transaction["balance"] = balance

    return cash_transactions


def get_security_transactions(client, start_date, end_date, securities_summary):
    security_transactions = list()
    for symbol, security in securities_summary.items():
        transactions = (
            Transaction.objects.filter(
                client_id=client.client_id,
                date__gte=start_date,
                date__lte=end_date,
                symbol=symbol,
            )
            .order_by("date")
            .values("date", "description", "price", "quantity")
        )
        transactions = list(transactions)

        balance = securities_summary[symbol]["opening_quantity"]
        for transaction in transactions:
            balance = balance + transaction["quantity"]
            transaction["balance"] = balance
            transaction["value"] = transaction["quantity"] * transaction["price"]

        security_transactions.append(
            {"symbol": symbol, "transactions": list(transactions)}
        )
    # print(security_transactions)
    # security_transactions = (
    #     Transaction.objects.filter(
    #         client_id=client.client_id, date__gte=start_date, date__lte=end_date
    #     )
    #     .exclude(symbol="Cash Fund")
    #     .order_by("date")
    # )
    # print(security_transactions)
    return security_transactions
