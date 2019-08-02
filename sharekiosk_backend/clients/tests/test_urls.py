import uuid

import faker
from django.urls import reverse, resolve

from sharekiosk_backend.market.tests.factories import SecurityFactory


def test_user_client_api_v1():
    assert reverse("clients:user_client_api_v1") == f"/clients/api/v1/user/"
    assert resolve(f"/clients/api/v1/user/").view_name == "clients:user_client_api_v1"


def test_user_client_api_v2():
    assert reverse("clients:user_client_api_v2") == f"/clients/api/v2/user/"
    assert resolve(f"/clients/api/v2/user/").view_name == "clients:user_client_api_v2"


def test_cash_instruction_create_api_v1():
    assert (
        reverse("clients:cash_instruction_create_api_v1")
        == f"/clients/api/v1/cash/instruction/create/"
    )
    assert (
        resolve(f"/clients/api/v1/cash/instruction/create/").view_name
        == "clients:cash_instruction_create_api_v1"
    )


def test_cash_available_to_trade_api_v1():
    assert (
        reverse("clients:cash_available_to_trade_api_v1")
        == f"/clients/api/v1/cash/available_to_trade/"
    )
    assert (
        resolve(f"/clients/api/v1/cash/available_to_trade/").view_name
        == "clients:cash_available_to_trade_api_v1"
    )


def test_market_order_create_api_v1():
    assert (
        reverse("clients:market_order_create_api_v1")
        == f"/clients/api/v1/market/order/create/"
    )
    assert (
        resolve(f"/clients/api/v1/market/order/create/").view_name
        == "clients:market_order_create_api_v1"
    )


def test_market_available_to_sell_api_v1():
    security = SecurityFactory.build()
    assert (
        reverse(
            "clients:market_available_to_sell_api_v1",
            kwargs={"security_id": security.id},
        )
        == f"/clients/api/v1/market/available_to_sell/{security.id}/"
    )
    assert (
        resolve(f"/clients/api/v1/market/available_to_sell/{security.id}/").view_name
        == "clients:market_available_to_sell_api_v1"
    )


def test_client_create_api_v1():
    assert reverse("clients:client_create_api_v1") == f"/clients/api/v1/client/create/"
    assert (
        resolve(f"/clients/api/v1/client/create/").view_name
        == "clients:client_create_api_v1"
    )


def test_client_api_v1(proto_client_individual):
    assert (
        reverse("clients:client_api_v1", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/api/v1/client/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/api/v1/client/{proto_client_individual.uuid}/").view_name
        == "clients:client_api_v1"
    )


def test_client_api_v2(proto_client_individual):
    assert (
        reverse("clients:client_api_v2", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/api/v2/client/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/api/v2/client/{proto_client_individual.uuid}/").view_name
        == "clients:client_api_v2"
    )


def test_client_api_client_name_v1(proto_client_individual):
    assert (
        reverse(
            "clients:client_name_api_v1", kwargs={"uuid": proto_client_individual.uuid}
        )
        == f"/clients/api/v1/client_name/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(
            f"/clients/api/v1/client_name/{proto_client_individual.uuid}/"
        ).view_name
        == "clients:client_name_api_v1"
    )


def test_fica_upload_api_v1():
    assert reverse("clients:fica_upload_api_v1") == f"/clients/api/v1/fica/upload/"
    assert (
        resolve(f"/clients/api/v1/fica/upload/").view_name
        == "clients:fica_upload_api_v1"
    )


def test_client_portfolio_api_v1():
    assert reverse("clients:portfolio_api_v1") == f"/clients/api/v1/portfolio/"
    assert (
        resolve(f"/clients/api/v1/portfolio/").view_name == "clients:portfolio_api_v1"
    )


def test_client_portfolio_asset_allocation_api_v1():
    assert (
        reverse("clients:portfolio_asset_allocation_api_v1")
        == f"/clients/api/v1/portfolio/asset_allocation/"
    )
    assert (
        resolve(f"/clients/api/v1/portfolio/asset_allocation/").view_name
        == "clients:portfolio_asset_allocation_api_v1"
    )


def test_client_orders_api_v1():
    assert reverse("clients:orders_api_v1") == f"/clients/api/v1/orders/"
    assert resolve(f"/clients/api/v1/orders/").view_name == "clients:orders_api_v1"


def test_client_order_detail_api_v1():
    uuid_ = uuid.uuid4()
    assert (
        reverse("clients:order_detail_api_v1", kwargs={"id": uuid_})
        == f"/clients/api/v1/orders/detail/{uuid_}/"
    )
    assert (
        resolve(f"/clients/api/v1/orders/detail/{uuid_}/").view_name
        == "clients:order_detail_api_v1"
    )


def test_client_orders_cancel_api_v1():
    uuid_ = uuid.uuid4()
    assert (
        reverse("clients:orders_cancel_api_v1", kwargs={"id": uuid_})
        == f"/clients/api/v1/orders/cancel/{uuid_}/"
    )
    assert (
        resolve(f"/clients/api/v1/orders/cancel/{uuid_}/").view_name
        == "clients:orders_cancel_api_v1"
    )


def test_client_contracts_api_v1():
    assert reverse("clients:contracts_api_v1") == f"/clients/api/v1/contracts/"
    assert (
        resolve(f"/clients/api/v1/contracts/").view_name == "clients:contracts_api_v1"
    )


def test_client_contract_detail_api_v1():
    assert (
        reverse("clients:contract_detail_api_v1", kwargs={"order_id": "123"})
        == f"/clients/api/v1/contracts/detail/123/"
    )
    assert (
        resolve(f"/clients/api/v1/contracts/detail/123/").view_name
        == "clients:contract_detail_api_v1"
    )


def test_client_orders_good_till_date_choices_api_v1():
    assert (
        reverse("clients:orders_good_till_date_choices_api_v1")
        == f"/clients/api/v1/orders/good_till_date_choices/"
    )
    assert (
        resolve(f"/clients/api/v1/orders/good_till_date_choices/").view_name
        == "clients:orders_good_till_date_choices_api_v1"
    )


def test_cash_instruction_list():
    assert reverse("clients:cash_instruction_list") == f"/clients/cash_instructions/"
    assert (
        resolve(f"/clients/cash_instructions/").view_name
        == "clients:cash_instruction_list"
    )


def test_cash_instruction_client_list(proto_client_individual):
    assert (
        reverse(
            "clients:cash_instruction_client_list",
            kwargs={"uuid": proto_client_individual.uuid},
        )
        == f"/clients/cash_instructions/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/cash_instructions/{proto_client_individual.uuid}/").view_name
        == "clients:cash_instruction_client_list"
    )


def test_cash_instruction_create(proto_client_individual):
    assert (
        reverse(
            "clients:cash_instruction_create",
            kwargs={"uuid": proto_client_individual.uuid},
        )
        == f"/clients/cash_instruction/create/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(
            f"/clients/cash_instruction/create/{proto_client_individual.uuid}/"
        ).view_name
        == "clients:cash_instruction_create"
    )


def test_cash_instruction_update():
    assert (
        reverse("clients:cash_instruction_update", kwargs={"id": "12345", "status": 1})
        == "/clients/cash_instruction/update/12345/1/"
    )
    assert (
        resolve(f"/clients/cash_instruction/update/12345/1/").view_name
        == "clients:cash_instruction_update"
    )


def test_list():
    assert reverse("clients:list") == "/clients/"
    assert resolve("/clients/").view_name == "clients:list"


def test_detail(proto_client_individual):
    assert (
        reverse("clients:detail", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/{proto_client_individual.uuid}/").view_name
        == "clients:detail"
    )


def test_account_id_redirect(proto_client_individual):
    assert (
        reverse(
            "clients:account_id_redirect",
            kwargs={
                "account_id": proto_client_individual.account_id,
                "view_name": "detail",
            },
        )
        == f"/clients/account_id/{proto_client_individual.account_id}/detail/"
    )
    assert (
        resolve(
            f"/clients/account_id/{proto_client_individual.account_id}/detail/"
        ).view_name
        == "clients:account_id_redirect"
    )


def test_update(proto_client_individual):
    assert (
        reverse("clients:update", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/update/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/update/{proto_client_individual.uuid}/").view_name
        == "clients:update"
    )


def test_create():
    assert (
        reverse("clients:create", kwargs={"type": "individual"})
        == "/clients/create/individual/"
    )
    assert resolve("/clients/create/individual/").view_name == "clients:create"


def test_autocomplete():
    assert reverse("clients:autocomplete") == "/clients/autocomplete/"
    assert resolve("/clients/autocomplete/").view_name == "clients:autocomplete"


def test_documents_detail(proto_client_individual):
    assert (
        reverse(
            "clients:documents_detail", kwargs={"uuid": proto_client_individual.uuid}
        )
        == f"/clients/documents/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/documents/{proto_client_individual.uuid}/").view_name
        == "clients:documents_detail"
    )


def test_documents_update(proto_client_individual):
    assert (
        reverse(
            "clients:documents_update", kwargs={"uuid": proto_client_individual.uuid}
        )
        == f"/clients/documents/update/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/documents/update/{proto_client_individual.uuid}/").view_name
        == "clients:documents_update"
    )


def test_fica():
    assert reverse("clients:fica_list") == f"/clients/fica/"
    assert resolve(f"/clients/fica/").view_name == "clients:fica_list"


def test_market_order_list():
    assert reverse("clients:market_order_list") == f"/clients/market_orders/"
    assert resolve(f"/clients/market_orders/").view_name == "clients:market_order_list"


def test_market_order_client_list(proto_client_individual):
    assert (
        reverse(
            "clients:market_order_client_list",
            kwargs={"uuid": proto_client_individual.uuid},
        )
        == f"/clients/market_orders/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/market_orders/{proto_client_individual.uuid}/").view_name
        == "clients:market_order_client_list"
    )


def test_market_order_detail():
    order_id = faker.Faker().pystr(max_chars=24)
    assert (
        reverse("clients:market_order_detail", kwargs={"id": order_id})
        == f"/clients/market_order/{order_id}/"
    )
    assert (
        resolve(f"/clients/market_order/{order_id}/").view_name
        == "clients:market_order_detail"
    )


def test_market_order_create(proto_client_individual):
    assert (
        reverse(
            "clients:market_order_create", kwargs={"uuid": proto_client_individual.uuid}
        )
        == f"/clients/market_order/create/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(
            f"/clients/market_order/create/{proto_client_individual.uuid}/"
        ).view_name
        == "clients:market_order_create"
    )


def test_market_order_update():
    order_uuid = uuid.uuid4()
    assert (
        reverse("clients:market_order_update", kwargs={"id": order_uuid, "status": "1"})
        == f"/clients/market_order/update/{order_uuid}/1/"
    )
    assert (
        resolve(f"/clients/market_order/update/{order_uuid}/1/").view_name
        == "clients:market_order_update"
    )


def test_workflow(proto_client_individual):
    assert (
        reverse("clients:workflow", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/workflow/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/workflow/{proto_client_individual.uuid}/").view_name
        == "clients:workflow"
    )


def test_cash_instructions_table():
    assert (
        reverse("clients:cash_instructions_html_table")
        == f"/clients/html/cash_instructions/table/"
    )
    assert (
        resolve(f"/clients/html/cash_instructions/table/").view_name
        == "clients:cash_instructions_html_table"
    )


def test_market_orders_table():
    assert (
        reverse("clients:market_orders_html_table")
        == f"/clients/html/market_orders/table/"
    )
    assert (
        resolve(f"/clients/html/market_orders/table/").view_name
        == "clients:market_orders_html_table"
    )
