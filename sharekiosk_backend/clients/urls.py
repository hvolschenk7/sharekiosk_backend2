from django.urls import path

from sharekiosk_backend.clients import html_views
from . import views
from .api import views as api_views

app_name = "clients"

urlpatterns = [
    # APIs
    path("api/v2/user/", view=api_views.user_client_view_v2, name="user_client_api_v2"),
    path(
        "api/v2/cash/instruction/create/",
        view=api_views.cash_instruction_create_view_v2,
        name="cash_instruction_create_api_v2",
    ),
    path(
        "api/v2/cash/available_to_trade/",
        view=api_views.client_cash_available_to_trade_view_v2,
        name="cash_available_to_trade_api_v2",
    ),
    path(
        "api/v2/market/order/create/",
        view=api_views.market_order_create_view_v2,
        name="market_order_create_api_v2",
    ),
    path(
        "api/v2/market/available_to_sell/<str:security_id>/",
        view=api_views.market_available_to_sell_view_v2,
        name="market_available_to_sell_api_v2",
    ),
    path(
        "api/v2/client/create/",
        view=api_views.client_create_view_v2,
        name="client_create_api_v2",
    ),
    path(
        "api/v2/client/<uuid:uuid>/",
        view=api_views.client_view_v2,
        name="client_api_v2",
    ),
    path(
        "api/v2/client_name/<uuid:uuid>/",
        view=api_views.client_name_view_v2,
        name="client_name_api_v2",
    ),
    path(
        "api/v2/verify_bank_account/<uuid:uuid>/",
        view=api_views.client_verify_bank_account_view_v2,
        name="client_verify_bank_account_api_v2",
    ),
    path(
        "api/v2/mandate_approved_at/<uuid:uuid>/",
        view=api_views.client_mandate_approved_at_view_v2,
        name="client_mandate_approved_at_api_v2",
    ),
    path(
        "api/v2/pip_status/<uuid:uuid>/",
        view=api_views.pip_status_view_v2,
        name="pip_status_api_v2",
    ),
    path(
        "api/v2/fica/upload/",
        view=api_views.fica_upload_doc_view_v2,
        name="fica_upload_api_v2",
    ),
    path(
        "api/v2/portfolio/",
        view=api_views.client_portfolio_view_v2,
        name="portfolio_api_v2",
    ),
    path(
        "api/v2/portfolio/asset_allocation/",
        view=api_views.client_portfolio_asset_allocation_view_v2,
        name="portfolio_asset_allocation_api_v2",
    ),
    path("api/v2/orders/", view=api_views.client_orders_view_v2, name="orders_api_v2"),
    path(
        "api/v2/orders/detail/<str:id>/",
        view=api_views.client_order_detail_view_v2,
        name="order_detail_api_v2",
    ),
    path(
        "api/v2/orders/cancel/<str:id>/",
        view=api_views.client_orders_cancel_view_v2,
        name="orders_cancel_api_v2",
    ),
    path("api/v2/cash_instructions/", view=api_views.client_cash_instructions_view_v2, name="cash_instructions_api_v2"),
    path(
        "api/v2/contracts/",
        view=api_views.client_contracts_view_v2,
        name="contracts_api_v2",
    ),
    path(
        "api/v2/contracts/detail/<str:order_id>/",
        view=api_views.client_contract_detail_view_v2,
        name="contract_detail_api_v2",
    ),
    path(
        "api/v2/orders/good_till_date_choices/",
        view=api_views.client_orders_good_till_date_choices_view_v2,
        name="orders_good_till_date_choices_api_v2",
    ),
    path(
        "api/v2/statements/generate/<uuid:uuid>/<str:start>/<str:end>/",
        api_views.statement_view_v2,
        name="generate_statement",
    ),
    path(
        "api/v2/contract_notes/generate/<str:order_id>/",
        api_views.contract_note_view_v2,
        name="contract_note_view",
    ),
    path(
        "api/v2/outstanding_client_documents/<uuid:uuid>/",
        view=api_views.outstanding_client_documents_view_v2,
        name="outstanding_client_documents_view",
        ),
    path(
        "api/v2/documents/<uuid:uuid>/<int:type_id>/",
        view=api_views.fica_document_view_v2,
        name="fica_document_view_api_v2",
    ),
    path(
        "api/v2/documents/<uuid:uuid>/",
        view=api_views.fica_document_view_v2,
        name="fica_document_upload_view_api_v2",
    ),

    # Views
    path("", view=views.client_list_view, name="list"),
    path("<uuid:uuid>/", views.client_detail_view, name="detail"),
    path(
        "account_id/<str:account_id>/<str:view_name>/",
        views.client_account_id_redirect_view,
        name="account_id_redirect",
    ),
    path("update/<uuid:uuid>/", views.client_update_view, name="update"),
    path("create/<str:type>/", views.client_create_view, name="create"),
    path("autocomplete/", view=views.client_autocomplete_view, name="autocomplete"),
    path(
        "cash_instructions/",
        views.cash_instruction_list_view,
        name="cash_instruction_list",
    ),
    path(
        "cash_instructions/<uuid:uuid>/",
        views.cash_instruction_client_list_view,
        name="cash_instruction_client_list",
    ),
    path(
        "cash_instruction/create/<uuid:uuid>/",
        views.cash_instruction_create_view,
        name="cash_instruction_create",
    ),
    path(
        "cash_instruction/update/<int:id>/<int:status>/",
        views.cash_instruction_update_view,
        name="cash_instruction_update",
    ),
    path("cash_withdrawal_instructions/",
         view=views.cash_withdrawal_instruction_list_view,
         name="cash_withdrawal_instruction_list"),
    path("documents/<uuid:uuid>/", views.document_detail_view, name="documents_detail"),
    path(
        "documents/update/<uuid:uuid>/",
        views.document_update_view,
        name="documents_update",
    ),
    path("fica/", views.fica_list_view, name="fica_list"),
    path("market_orders/", views.market_order_list_view, name="market_order_list"),
    path(
        "market_orders/<uuid:uuid>/",
        views.market_order_client_list_view,
        name="market_order_client_list",
    ),
    path(
        "market_order/<str:id>/",
        views.market_order_detail_view,
        name="market_order_detail",
    ),
    path(
        "market_order/create/<uuid:uuid>/",
        views.market_order_create_view,
        name="market_order_create",
    ),
    path(
        "market_order/update/<str:id>/<str:status>/",
        views.market_order_update_view,
        name="market_order_update",
    ),
    path("documents/<uuid:uuid>/", views.document_detail_view, name="documents_detail"),
    path(
        "documents/update/<uuid:uuid>/",
        views.document_update_view,
        name="documents_update",
    ),
    path("workflow/<uuid:uuid>/", views.workflow_view, name="workflow"),
    # Rendered HTML fragments
    path(
        "html/cash_instructions/table/",
        view=html_views.cash_instructions_html_table_view,
        name="cash_instructions_html_table",
    ),
    path(
        "html/market_orders/table/",
        view=html_views.market_orders_html_table_view,
        name="market_orders_html_table",
    ),
]
