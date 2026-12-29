import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SCREENER_SOURCES", os.path.join(tempfile.mkdtemp(), "sources.json"))  # les tests n'écrivent jamais dans data/


def pytest_sessionfinish(session, exitstatus):
    """Sur GitHub (TESTS_COMPLETS=1), un test ignoré est un échec : la suite ne doit pas se vider sans bruit."""
    if os.environ.get("TESTS_COMPLETS") and exitstatus == 0:
        rep = session.config.pluginmanager.get_plugin("terminalreporter")
        if rep and rep.stats.get("skipped"):
            rep.write_line(f"{len(rep.stats['skipped'])} tests ignorés alors que tous doivent tourner", red=True)
            session.exitstatus = 1


def pytest_terminal_summary(terminalreporter):
    """Sur GitHub, chaque échec devient une annotation : son nom et sa cause se lisent sans ouvrir le journal."""
    if os.environ.get("GITHUB_ACTIONS"):
        for rep in (terminalreporter.stats.get("failed", []) + terminalreporter.stats.get("error", []))[:9]:
            crash = getattr(rep.longrepr, "reprcrash", None)
            msg = str(crash.message if crash else rep.longrepr)[:600].replace("%", "%25").replace("\r", "").replace("\n", "%0A")
            terminalreporter.write_line(f"::error::{rep.nodeid.replace('::', ' > ')} : {msg}")
