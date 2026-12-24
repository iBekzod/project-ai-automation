import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import i18n


@pytest.mark.parametrize("text,want", [
    ("Привет, почему не работает оплата заказа?", "ru"),
    ("Проверь, пожалуйста, логи за вчера", "ru"),
    ("Hello, can you check why the export is failing?", "en"),
    ("please show me the last commit", "en"),
    ("Salom, to'lov nega ishlamayapti? tekshirib bering", "uz"),
    ("buyurtma xatosini tuzat, iltimos", "uz"),
    ("Салом, нега ишламаяпти", "ru"),
    ("Бу ўзгариш қайси файлда?", "uz"),
])
def test_detect(text, want):
    assert i18n.detect_language(text) == want


def test_default_when_ambiguous():
    assert i18n.detect_language("ok") == "uz"
    assert i18n.detect_language("", default="ru") == "ru"
    assert i18n.detect_language("123 ???", default="en") == "en"
    assert i18n.detect_language("ok", default="bogus") == "uz"


def test_directive_mentions_languages_and_detected():
    d = i18n.language_directive("Привет, как дела с релизом?")
    assert "Uzbek (Latin script)" in d and "Russian" in d and "English" in d
    assert "Detected language of the latest message: Russian" in d
    assert "Detected language of the latest message: English" in i18n.language_directive("how are you doing today")


def test_tr_all_langs_have_all_keys():
    for k, row in i18n._T.items():
        assert set(row) == set(i18n.LANGS), k
    assert i18n.tr("chat_stopped", "ru", name="a") == "[a] остановлен."
    assert i18n.tr("chat_stopped", "xx", name="a") == "[a] to'xtatildi."
    assert i18n.tr("agent_timeout", "en", s=5).startswith("Timed out (5s)")
    assert i18n.tr("nope") == "nope"


@pytest.mark.parametrize("fn", ["chat_with_claude", "agent_chat"])
@pytest.mark.parametrize("msg,lang", [("Привет, покажи последний коммит", "Russian"), ("hello, show me the last commit please", "English"), ("salom, oxirgi commitni ko'rsat", "Uzbek")])
def test_prompt_carries_directive(monkeypatch, fn, msg, lang):
    import claude_runner as cr
    seen = {}

    def fake_run(args, input=None, **kw):
        seen["prompt"] = input
        return SimpleNamespace(returncode=0, stdout='{"result":"ok","session_id":"s1"}', stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(cr.db, "record_usage", lambda *a, **k: None)
    monkeypatch.setattr(cr, "_resolve_cli", lambda n: "claude")
    out, _ = getattr(cr, fn)(None, msg)
    assert out == "ok"
    assert f"Detected language of the latest message: {lang}" in seen["prompt"]
    assert seen["prompt"].rstrip().endswith(msg) or msg in seen["prompt"]


def test_localized_empty_and_errors(monkeypatch):
    import claude_runner as cr
    assert cr.chat_with_claude(None, "")[0] == "(bo'sh xabar)"
    monkeypatch.setattr(cr, "_resolve_cli", lambda n: "claude")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=3, stdout="", stderr="x"))
    assert "ошибкой 3" in cr.chat_with_claude(None, "Привет, что с логами?")[0]
    assert "error 3" in cr.chat_with_claude(None, "hello can you check the logs")[0]
