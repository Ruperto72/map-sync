import logging
import logger as log_module


def test_setup_creates_log_file(tmp_path, monkeypatch):
    log_path = tmp_path / "map_sync.log"
    monkeypatch.setattr(log_module, "LOG_PATH", log_path)
    log_module._log.handlers.clear()
    log_module.setup()
    log_module.info("test message")
    assert log_path.exists()
    assert "test message" in log_path.read_text()
    log_module._log.handlers.clear()
    log_module._log.addHandler(logging.NullHandler())


def test_notify_calls_registered_fn():
    received = []
    log_module.set_notify(lambda title, msg: received.append((title, msg)))
    log_module.notify("MyTitle", "MyMessage")
    assert received == [("MyTitle", "MyMessage")]
    log_module.set_notify(None)


def test_notify_without_fn_does_not_crash():
    log_module.set_notify(None)
    log_module.notify("Title", "Message")
