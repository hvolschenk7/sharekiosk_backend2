import pytest

from ..html_views import HTMLFragmentView


class TestHTMLFragmentView:
    def test_get_html_fragment_not_implemented(self, rf):
        class HTMLFragmentViewMock(HTMLFragmentView):
            pass

        with pytest.raises(NotImplementedError):
            HTMLFragmentViewMock()._get_html_fragment(rf.get("/"))

    def test_get_html_fragment(self, rf):
        class HTMLFragmentViewMock(HTMLFragmentView):
            def _get_html_fragment(self, request, *args, **kwargs):
                return "<div>this is a test</div>"

        assert (
            HTMLFragmentViewMock()._get_html_fragment(rf.get("/"))
            == "<div>this is a test</div>"
        )

    def test_get(self, rf):
        class HTMLFragmentViewMock(HTMLFragmentView):
            def _get_html_fragment(self, request, *args, **kwargs):
                return "<div>this is a test</div>"

        response = HTMLFragmentViewMock().get(rf.get("/"))
        assert (
            response.content
            == b'{"success": false, "message": null, "data": "<div>this is a test</div>"}'
        )
