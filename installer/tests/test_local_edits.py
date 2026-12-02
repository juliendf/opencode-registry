"""
Tests for local-modification protection in CopyManager.

Installs must not silently clobber locally edited files, and uninstall must
not delete them outright (DEFECT 2 fix). Behavior:

- install: refuse to overwrite a locally modified file without ``force``;
  with ``force``, back up to ``<file>.<timestamp>.bak`` first.
- uninstall: refuse to delete a locally modified file without ``force``.
"""

import shutil
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from opencode_config.config import Config
from opencode_config.utils.copy import CopyManager
from opencode_config.utils.installed_db import InstalledDB

TIERED_AGENT = "---\nname: Tiered\ndescription: t\ntype: agent\nmodel_tier: high\n---\n# Tiered\n"


@pytest.fixture
def temp_dir():
    """Temporary directory for each test."""
    d = tempfile.mkdtemp()
    yield Path(d)
    shutil.rmtree(d)


@pytest.fixture
def mock_config(temp_dir):
    """Config instance pointing to temp dirs."""
    config = MagicMock(spec=Config)
    config.model_tiers = {
        "high": "github-copilot/claude-sonnet-4.5",
        "medium": "github-copilot/claude-sonnet-4",
        "low": "github-copilot/claude-haiku-4.5",
        "free": "github-copilot/gpt-4o-mini",
    }
    config.get_model_for_tier.side_effect = lambda tier: {
        "high": "github-copilot/claude-sonnet-4.5",
        "medium": "github-copilot/claude-sonnet-4",
        "low": "github-copilot/claude-haiku-4.5",
        "free": "github-copilot/gpt-4o-mini",
    }.get(tier)
    return config


@pytest.fixture
def registry(temp_dir):
    """Mock registry with opencode/ structure."""
    reg = temp_dir / "registry"
    (reg / "opencode" / "agents").mkdir(parents=True)
    return reg


@pytest.fixture
def target_dir(temp_dir):
    """Target installation directory."""
    t = temp_dir / "target"
    t.mkdir()
    return t


@pytest.fixture
def db(temp_dir):
    """InstalledDB backed by a temp JSON file."""
    return InstalledDB(db_path=temp_dir / "installed.json")


@pytest.fixture
def copy_manager(registry, target_dir, mock_config, db):
    """CopyManager wired to the InstalledDB, like the CLI commands do."""
    return CopyManager(registry, target_dir, mock_config, db=db)


def _add_agent(registry: Path, name: str = "tiered.md", content: str = TIERED_AGENT):
    (registry / "opencode" / "agents" / name).write_text(content)


class TestInstallFingerprintRecording:
    def test_install_records_file_fingerprints(self, copy_manager, registry, db):
        _add_agent(registry)
        copy_manager.install_package("opencode")
        assert "agents/tiered.md" in db.data["fileFingerprints"]

    def test_reinstall_overwrites_clean_file_without_backup(
        self, copy_manager, registry, target_dir
    ):
        """A clean reinstall updates the file and leaves no .bak files."""
        _add_agent(registry)
        copy_manager.install_package("opencode")
        copy_manager.install_package("opencode")

        content = (target_dir / "agents" / "tiered.md").read_text()
        assert "model: github-copilot/claude-sonnet-4.5" in content
        assert not list(target_dir.rglob("*.bak"))


class TestInstallProtectsModifiedFiles:
    def test_install_refuses_locally_modified_file(self, copy_manager, registry, target_dir):
        _add_agent(registry)
        copy_manager.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        copy_manager.install_package("opencode")

        # Local edit survives untouched
        assert "locally edited" in target.read_text()

    def test_install_force_overwrites_with_backup(self, copy_manager, registry, target_dir):
        _add_agent(registry)
        copy_manager.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        copy_manager.install_package("opencode", force=True)

        # Fresh content installed, local edit preserved in a .bak sibling
        assert "model: github-copilot/claude-sonnet-4.5" in target.read_text()
        backups = list((target_dir / "agents").glob("tiered.md.*.bak"))
        assert len(backups) == 1
        assert "locally edited" in backups[0].read_text()

    def test_install_refuses_file_without_recorded_fingerprint(
        self, registry, target_dir, mock_config, db
    ):
        """A foreign file at the target path is treated as locally modified."""
        _add_agent(registry)
        target = target_dir / "agents" / "tiered.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("---\ndescription: user made this\n---\n# Mine\n")

        cm = CopyManager(registry, target_dir, mock_config, db=db)
        cm.install_package("opencode")
        assert "user made this" in target.read_text()


class TestUninstallProtectsModifiedFiles:
    def test_uninstall_refuses_locally_modified_file(self, copy_manager, registry, target_dir):
        _add_agent(registry)
        copy_manager.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        copy_manager.uninstall_package("opencode")

        assert target.exists()
        assert "locally edited" in target.read_text()

    def test_uninstall_force_deletes_modified_file_with_backup(
        self, copy_manager, registry, target_dir
    ):
        _add_agent(registry)
        copy_manager.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        copy_manager.uninstall_package("opencode", force=True)

        assert not target.exists()
        backups = list((target_dir / "agents").glob("tiered.md.*.bak"))
        assert len(backups) == 1
        assert "locally edited" in backups[0].read_text()

    def test_uninstall_removes_clean_file(self, copy_manager, registry, target_dir):
        _add_agent(registry)
        copy_manager.install_package("opencode")
        copy_manager.uninstall_package("opencode")
        assert not (target_dir / "agents" / "tiered.md").exists()

    def test_uninstall_dry_run_reports_skipped_modified_files(
        self, copy_manager, registry, target_dir
    ):
        _add_agent(registry)
        copy_manager.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        copy_manager.uninstall_package("opencode", dry_run=True)
        assert target.exists()


class TestFallbackWithoutRecordedFingerprint:
    def test_no_db_and_no_record_compares_against_rendered_source(
        self, registry, target_dir, mock_config
    ):
        """CopyManager without a db still detects edits via fresh render comparison."""
        _add_agent(registry)
        cm = CopyManager(registry, target_dir, mock_config)
        cm.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        cm.install_package("opencode")
        assert "locally edited" in target.read_text()


class TestUpdateFlowProtection:
    def test_update_does_not_clobber_modified_files(self, copy_manager, registry, target_dir):
        """The update flow (uninstall + reinstall) preserves local edits."""
        _add_agent(registry)
        copy_manager.install_package("opencode")

        target = target_dir / "agents" / "tiered.md"
        target.write_text("---\ndescription: locally edited\n---\n# Mine\n")

        copy_manager.uninstall_package("opencode")
        copy_manager.install_package("opencode")

        assert "locally edited" in target.read_text()
