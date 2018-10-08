from django.urls import reverse, resolve


def test_detail(proto_client_individual):
    assert (
        reverse("clients:detail", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/{proto_client_individual.uuid}/").view_name
        == "clients:detail"
    )


def test_list():
    assert reverse("clients:list") == "/clients/"
    assert resolve("/clients/").view_name == "clients:list"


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
    assert (
        reverse("clients:autocomplete")
        == "/clients/autocomplete/"
    )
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


def test_workflow(proto_client_individual):
    assert (
        reverse("clients:workflow", kwargs={"uuid": proto_client_individual.uuid})
        == f"/clients/workflow/{proto_client_individual.uuid}/"
    )
    assert (
        resolve(f"/clients/workflow/{proto_client_individual.uuid}/").view_name
        == "clients:workflow"
    )


def test_fica():
    assert reverse("clients:fica_list") == f"/clients/fica/"
    assert resolve(f"/clients/fica/").view_name == "clients:fica_list"
