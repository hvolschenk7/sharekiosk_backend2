from ..views import JsonResponseResultMixin


class TestJsonResponseResultMixin:
    def test_get_result(self):
        result = JsonResponseResultMixin.build_response(
            True, "test message", {"key_1": "value_1", "key_2": "value_2"}
        )
        assert (
            result.content
            == b'{"success": true, "message": "test message", "data": {"key_1": "value_1", "key_2": "value_2"}}'
        )

    def test_get_result_no_message(self):
        result = JsonResponseResultMixin.build_response(
            False, None, data={"test_key": "test_value"}
        )
        assert (
            result.content
            == b'{"success": false, "message": null, "data": {"test_key": "test_value"}}'
        )

    def test_get_result_no_data(self):
        result = JsonResponseResultMixin.build_response(False, "test message")
        assert (
            result.content
            == b'{"success": false, "message": "test message", "data": {}}'
        )
