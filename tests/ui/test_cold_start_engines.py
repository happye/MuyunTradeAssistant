import pytest

@pytest.fixture
def real_offline_engines(monkeypatch):
    from src import config
    from src.chat import tools
    cfg = config.load_config()
    for section in ("ai", "rag", "event"):
        cfg.setdefault(section, {})["enabled"] = False
    monkeypatch.setattr(config, "load_config", lambda: cfg)
    for attr in ("_scanner_engine", "_orchestrator", "_portfolio_manager", "_rag_service"):
        monkeypatch.setattr(tools, attr, None)
    yield tools
    tools.shutdown_engines()

def test_web_cold_start_keeps_real_engines(monkeypatch, real_offline_engines):
    from src.web import app as web
    for attr in ("_scanner", "_orchestrator", "_portfolio"):
        monkeypatch.setattr(web, attr, None)
    assert web._init_engines()
    assert web._scanner is not None and web._scanner is real_offline_engines._scanner_engine
    assert web._orchestrator is not None and web._orchestrator is real_offline_engines._orchestrator

@pytest.mark.asyncio
async def test_tui_cold_start_keeps_real_engines(real_offline_engines):
    from src.tui.app import MuyunTUI
    app = MuyunTUI()
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app._engines_ready
        assert app._scanner is not None and app._scanner is real_offline_engines._scanner_engine
        assert app._orchestrator is not None and app._orchestrator is real_offline_engines._orchestrator
