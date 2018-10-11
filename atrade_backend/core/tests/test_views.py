from ..views import JsonResponseResultMixin


class TestJsonResponseResultMixin:
    def test_get_result(self):
        result = JsonResponseResultMixin.get_result(
            True, "test message", {"key_1": "value_1", "key_2": "value_2"}
        )
        assert (
            result.content
            == b'{"success": true, "message": "test message", "data": {"key_1": "value_1", "key_2": "value_2"}}'
        )

    def test_get_result_no_message(self):
        result = JsonResponseResultMixin.get_result(False, None)
        assert result.content == b'{"success": false, "message": null, "data": {}}'

    def test_get_result_no_data(self):
        result = JsonResponseResultMixin.get_result(False, "test message")
        assert (
            result.content
            == b'{"success": false, "message": "test message", "data": {}}'
        )
