import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import generate  # noqa: E402


def test_build_dedupes_and_keeps_lives():
    sources = [
        {"key": "a", "name": "A", "type": 1, "api": "https://example.com/api.php/provide/vod/"},
        {"key": "a2", "name": "A again", "type": 1, "api": "https://example.com/api.php/provide/vod/"},
        {"key": "off", "name": "Off", "type": 1, "api": "https://example.org/api/", "enabled": False},
        {"key": "bad", "name": "Bad", "type": 1, "api": "not-a-url"},
    ]
    settings = {"lives": [{"name": "live", "type": 0, "url": "https://example.com/result.m3u"}]}
    config, status = generate.build(sources, settings, offline=True)
    assert [s["key"] for s in config["sites"]] == ["a"]
    assert config["lives"][0]["url"].endswith("result.m3u")
    assert status["sites_published"] == 1


def test_probe_url_adds_ac_list():
    assert generate.probe_url("https://example.com/api.php/provide/vod/").endswith("?ac=list")
    assert "ac=detail" in generate.probe_url("https://example.com/api/?ac=detail")
