"""Offline refresh checks. Network access is never needed."""
import json
from unittest.mock import patch
import numpy as np
import pytest
from app import marketdata as m


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "ROOT", str(tmp_path))
    folder = tmp_path / "raw"
    folder.mkdir()
    return folder


@pytest.mark.parametrize("name,source,reader", [
    ("sp500.wiki", "Wikipedia", m.constituents),
    ("hist.wiki", "Wikipedia", m.changes),
    ("company_tickers.json", "SEC", m.ticker_ciks),
])
@pytest.mark.parametrize("bad", [b"", b"<html>rate limited</html>", b'{"error":"busy"}', b"truncated"])
def test_invalid_response_preserves_file(cache, name, source, reader, bad):
    p = cache / name
    p.write_bytes(b"previous")
    with patch.object(m, "_get", return_value=bad), pytest.raises(ValueError, match=source):
        reader(refresh=True)
    assert p.read_bytes() == b"previous"


def test_usable_cache_survives_and_recovers(cache):
    good = b'{"0":{"ticker":"abc","cik_str":42}}'
    with patch.object(m, "_get", side_effect=[good, b"bad", good.replace(b"42", b"43")]):
        assert m.ticker_ciks(True) == {"ABC": 42}
        with pytest.raises(ValueError, match="SEC"):
            m.ticker_ciks(True)
        assert m.ticker_ciks() == {"ABC": 42}
        assert m.ticker_ciks(True) == {"ABC": 43}


def test_interrupted_replace(cache):
    p = cache / "company_tickers.json"
    p.write_bytes(b"previous")
    with patch.object(m.os, "replace", side_effect=OSError("disk")), pytest.raises(OSError):
        m._cache(p.name, lambda: b'{"0":{"ticker":"XYZ","cik_str":3}}', True)
    assert list(cache.iterdir()) == [p]
    assert p.read_bytes() == b"previous"


def test_prices_error(cache):
    p = cache / "px" / "DEMO.json"
    p.parent.mkdir()
    p.write_bytes(b"previous")
    assert m._cache("px/DEMO.json", lambda: b'{"chart":{"result":null}}', True) is None
    assert p.read_bytes() == b"previous"


def test_table_success(cache):
    table = b'{| id="constituents"\n|-\n! headers\n|-\n| ABC || Example || Services || Demo || USA || 2001-01-01 || 42\n|}'
    with patch.object(m, "_get", return_value=table):
        assert m.constituents(True)[0]["ticker"] == "ABC"
    assert m.constituents()[0]["cik"] == 42


@pytest.mark.parametrize("status", [403, 404, 429])
def test_http_failure(cache, status):
    from urllib.error import HTTPError
    err = HTTPError("https://www.sec.gov/files/company_tickers.json", status, "blocked", {}, None)
    with patch.object(m.urllib.request, "urlopen", side_effect=err) as get:
        with pytest.raises(ValueError, match=f"SEC ticker list.*HTTP {status}") as e:
            m.ticker_ciks(True)
        assert get.call_count == 1
        assert status != 403 or "VF_SEC_CONTACT" in str(e.value)
    assert not list(cache.iterdir())


def test_missing_optional_ticker_is_allowed(cache):
    from urllib.error import HTTPError
    with patch.object(m.urllib.request, "urlopen", side_effect=HTTPError("https://example.org", 404, "", {}, None)):
        assert m._get("https://example.org") is None


@pytest.fixture
def market(cache, monkeypatch):
    day = m.dt.date(2024, 1, 31)
    company = dict(ticker="ABC", name="Example", sector="Services", sub="Demo", cik=42)
    monkeypatch.setattr(m, "_get", lambda *args: pytest.fail("Unexpected network request"))
    monkeypatch.setattr(m, "month_ends", lambda: [day])
    monkeypatch.setattr(m, "constituents", lambda refresh: [company])
    monkeypatch.setattr(m, "changes", lambda refresh: [])
    monkeypatch.setattr(m, "ticker_ciks", lambda refresh: {})
    monkeypatch.setattr(m, "shares_frames", lambda refresh: {42: [(day, 10)]})
    monkeypatch.setattr(m, "name_ciks", lambda name: [])
    monkeypatch.setattr(m, "shares_concepts", lambda cik, refresh: [])
    monkeypatch.setattr(m, "prices", lambda ticker, refresh: ([(day, 5)], []))
    return cache.parent


def test_panel_round_trip(market):
    report = m.build()
    sidecar = market / "meta.json"
    assert not sidecar.exists()
    sidecar.write_text('{"info": {}}')
    panel, meta = m.load()
    assert set(panel) == {"dates", "tickers", "cap", "px", "inidx"}
    assert panel["dates"].tolist() == ["2024-01-31"]
    assert panel["tickers"].tolist() == ["ABC"]
    assert panel["cap"][0, 0] == 50 and panel["px"][0, 0] == 5
    assert meta["info"]["ABC"]["ciks"] == [42]
    assert meta["changes"] == [] and meta["built"].endswith("Z")
    assert report == m.coverage()
    assert report["rows"][0]["with_cap"] == 1


@pytest.mark.parametrize("stage", ["write", "replace"])
def test_interrupted_panel_preserves_generation(market, stage):
    m.build()
    path = market / "panel.npz"
    before = path.read_bytes()

    def interrupt(file, **arrays):
        file.write(b"partial")
        raise OSError("disk")

    failure = (patch.object(np, "savez_compressed", interrupt) if stage == "write"
               else patch.object(m.os, "replace", side_effect=OSError("disk")))
    with failure, pytest.raises(OSError, match="disk"):
        m.build(refresh=True)
    assert path.read_bytes() == before
    assert set(market.iterdir()) == {path, market / "raw"}
    assert m.load()[1]["info"]["ABC"]["name"] == "Example"


@pytest.mark.parametrize("source,value", [
    ("constituents", []), ("month_ends", []), ("shares_frames", {}),
    ("prices", ([], [])), ("prices", ([(m.dt.date(2024, 1, 31), 0)], [])),
])
def test_unusable_panel_preserves_generation(market, source, value):
    m.build()
    path = market / "panel.npz"
    before = path.read_bytes()
    with patch.object(m, source, return_value=value), pytest.raises(ValueError, match="No usable"):
        m.build(refresh=True)
    assert path.read_bytes() == before


def test_legacy_panel(market):
    meta = {"info": {"OLD": {"name": "Legacy"}}, "changes": [], "built": "old"}
    sidecar = market / "meta.json"
    sidecar.write_text(json.dumps(meta))
    np.savez_compressed(market / "panel.npz", cap=[[12.]], px=[[3.]], inidx=[[True]],
                        dates=["2020-01-31"], tickers=["OLD"])
    panel, loaded = m.load()
    assert loaded == meta and panel["tickers"].tolist() == ["OLD"]
    m.build(refresh=True)
    assert "ABC" in m.load()[1]["info"]
    assert json.loads(sidecar.read_text()) == meta
