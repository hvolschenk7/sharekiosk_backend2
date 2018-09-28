from django.urls import reverse, resolve


def test_dashboard():
    assert reverse("dashboards:overview") == f"/dashboards/"
    assert resolve(f"/dashboards/").view_name == "dashboards:overview"


def test_client_stats_compare():
    assert (
        reverse(
            "dashboards:client_stats_compare",
            kwargs={"period_days": 90, "compare": "compare"},
        )
        == "/dashboards/client_stats/90/compare/"
    )
    assert (
        resolve("/dashboards/client_stats/90/compare/").view_name
        == "dashboards:client_stats_compare"
    )


def test_client_stats():
    assert (
        reverse("dashboards:client_stats", kwargs={"period_days": 90})
        == "/dashboards/client_stats/90/"
    )
    assert (
        resolve("/dashboards/client_stats/90/").view_name == "dashboards:client_stats"
    )


def test_fica_chart():
    assert reverse("dashboards:fica_chart") == "/dashboards/fica_chart/"
    assert resolve("/dashboards/fica_chart/").view_name == "dashboards:fica_chart"


def test_client_group_chart():
    assert reverse("dashboards:client_group_chart") == "/dashboards/client_group_chart/"
    assert (
        resolve("/dashboards/client_group_chart/").view_name
        == "dashboards:client_group_chart"
    )
