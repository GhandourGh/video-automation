import base64
import io

import pytest
from PIL import Image

from vam.budget import BudgetExceeded
from vam.errors import PermanentError
from vam.providers.images import AzureImages, CardImages, build_images


class _Resp:
    def __init__(self, status, payload=None, text=""):
        self.status_code, self._payload, self.text = status, payload, text

    def json(self):
        return self._payload


class _FakeRequests:
    RequestException = Exception

    def __init__(self, resp):
        self.resp, self.calls = resp, 0

    def post(self, *a, **kw):
        self.calls += 1
        return self.resp


def _png_b64():
    buf = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


@pytest.fixture
def azure_env(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.invalid/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test")
    monkeypatch.setenv("AZURE_OPENAI_IMAGE_DEPLOYMENT", "img")


def _images(guard, resp, price=0.02):
    imgs = AzureImages(guard, size="1536x1024", quality="low", price_per_image=price, style="s")
    imgs._requests = _FakeRequests(resp)
    return imgs


def test_azure_image_charged_through_guard(azure_env, guard, tmp_path):
    imgs = _images(guard, _Resp(200, {"data": [{"b64_json": _png_b64()}]}))
    imgs.make("a scene", "", tmp_path / "a.png", (1920, 1080), stage="visuals", video_id="v1")
    assert (tmp_path / "a.png").exists()
    assert guard.spent_video("v1") == pytest.approx(0.02)


def test_azure_image_refused_over_cap_makes_no_call(azure_env, guard, tmp_path):
    imgs = _images(guard, _Resp(200, {"data": [{"b64_json": _png_b64()}]}), price=0.25)
    with pytest.raises(BudgetExceeded):
        imgs.make("a", "", tmp_path / "a.png", (1, 1), stage="visuals", video_id="v1")
    assert imgs._requests.calls == 0


def test_azure_image_refusal_is_permanent_and_free(azure_env, guard, tmp_path):
    imgs = _images(guard, _Resp(400, text="content_filter"))
    with pytest.raises(PermanentError):
        imgs.make("a", "", tmp_path / "a.png", (1, 1), stage="visuals", video_id="v1")
    assert guard.spent_video("v1") == 0


def test_build_images_cards(cfg, guard):
    cfg.images.provider = "cards"
    imgs = build_images(cfg, guard)
    assert isinstance(imgs, CardImages) and imgs.publishable is False


def test_openai_images_uses_bearer_and_guard(monkeypatch, guard, tmp_path):
    from vam.providers.images import OpenAIImages
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "m")
    imgs = OpenAIImages(guard, size="1536x1024", quality="low", price_per_image=0.02, style="s")
    imgs._requests = _FakeRequests(_Resp(200, {"data": [{"b64_json": _png_b64()}]}))
    imgs.make("a", "", tmp_path / "a.png", (1, 1), stage="visuals", video_id="v1")
    assert imgs.headers["Authorization"] == "Bearer test"
    assert imgs.url.startswith("https://api.openai.com/")
    assert guard.spent_video("v1") == pytest.approx(0.02)
