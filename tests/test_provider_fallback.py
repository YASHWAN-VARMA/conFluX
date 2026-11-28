"""Gemini first, a second provider (Groq) only after every Gemini model has failed."""
import json
import sys
import types

import pytest

from conflux import llm
from conflux.config import LLMConfig


def _cfg(**kw):
    base = dict(base_url="https://gemini.test/", api_key="g-key", model="g-main",
                fallbacks=("g-alt",), base_url2="https://groq.test/", api_key2="q-key",
                model2="q-model", fallbacks2=(), offline=False, timeout=1.0,
                max_tokens=50)
    base.update(kw)
    return LLMConfig(**base)


@pytest.fixture()
def harness(tmp_path, monkeypatch):
    calls: list[tuple[str, str]] = []
    state = {"fail_hosts": set()}

    class FakeOpenAI:
        def __init__(self, base_url, api_key, **_):
            self.base_url = base_url
            self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))

        def _create(self, model, **_):
            calls.append((self.base_url, model))
            if any(h in self.base_url for h in state["fail_hosts"]):
                raise RuntimeError("429 rate limited")
            msg = types.SimpleNamespace(content=json.dumps({"by": model}))
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)], usage=None)

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setattr(llm, "SPEND_FILE", tmp_path / "spend.json")
    client = llm.Client(cache_path=tmp_path / "cache.jsonl")
    return client, calls, state


def test_primary_answers_without_touching_backup(harness, monkeypatch):
    client, calls, _ = harness
    monkeypatch.setattr(llm, "LLM", _cfg())
    assert client.complete_json("s", "u") == {"by": "g-main"}
    assert [c[0] for c in calls] == ["https://gemini.test/"]


def test_backup_runs_after_all_primary_models_fail(harness, monkeypatch):
    client, calls, state = harness
    monkeypatch.setattr(llm, "LLM", _cfg())
    state["fail_hosts"] = {"gemini.test"}
    assert client.complete_json("s", "u") == {"by": "q-model"}
    assert calls == [("https://gemini.test/", "g-main"),
                     ("https://gemini.test/", "g-alt"),
                     ("https://groq.test/", "q-model")]


def test_backup_alone_is_usable(harness, monkeypatch):
    client, calls, _ = harness
    monkeypatch.setattr(llm, "LLM", _cfg(api_key=""))
    assert llm.LLM.usable
    assert client.complete_json("s", "u") == {"by": "q-model"}
    assert [c[0] for c in calls] == ["https://groq.test/"]


def test_both_providers_failing_raises(harness, monkeypatch):
    client, _, state = harness
    monkeypatch.setattr(llm, "LLM", _cfg())
    state["fail_hosts"] = {"gemini.test", "groq.test"}
    with pytest.raises(llm.LLMUnavailable):
        client.complete_json("s", "u")


def test_no_backup_configured_keeps_old_behaviour(harness, monkeypatch):
    client, calls, state = harness
    monkeypatch.setattr(llm, "LLM", _cfg(api_key2=""))
    state["fail_hosts"] = {"gemini.test"}
    with pytest.raises(llm.LLMUnavailable):
        client.complete_json("s", "u")
    assert all(c[0] == "https://gemini.test/" for c in calls)


def test_offline_blocks_both(harness, monkeypatch):
    client, calls, _ = harness
    monkeypatch.setattr(llm, "LLM", _cfg(offline=True))
    with pytest.raises(llm.LLMUnavailable):
        client.complete_json("s", "u")
    assert calls == []


def test_the_backup_provider_has_its_own_model_fallbacks():
    """A provider can retire a model mid-event, so the backup needs its own list."""
    cfg = _cfg(model2="q-model", fallbacks2=("q-alt", "q-alt2"))
    backup = [(u, m) for u, _k, m in cfg.attempts() if "groq.test" in u]
    assert [m for _u, m in backup] == ["q-model", "q-alt", "q-alt2"]


def test_attempts_are_ordered_primary_first_then_backup():
    cfg = _cfg()
    models = [m for _u, _k, m in cfg.attempts()]
    assert models == ["g-main", "g-alt", "q-model"]


def test_a_dead_primary_still_answers_from_the_backup(harness):
    client, calls, state = harness
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(llm, "LLM", _cfg())
        state["fail_hosts"].add("gemini.test")
        got = client.complete_json("s", "u-backup")
    assert got == {"by": "q-model"}
    assert "groq.test" in client.last_used


def test_both_providers_down_raises(harness):
    client, calls, state = harness
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(llm, "LLM", _cfg())
        state["fail_hosts"].update({"gemini.test", "groq.test"})
        with pytest.raises(llm.LLMUnavailable):
            client.complete_json("s", "u-dead")


def test_describe_masks_every_key():
    from conflux.config import LLMConfig
    cfg = LLMConfig(base_url="https://g.test", api_key="AQ.SECRETSECRETSECRET",
                    model="g", base_url2="https://q.test", api_key2="gsk_SECRETSECRET",
                    model2="q")
    described = cfg.describe()
    assert [d["name"] for d in described] == ["primary", "secondary"]
    for d in described:
        assert "SECRETSECRETSECRET" not in d["key"]
