"""Tests para el motor de instalacion y onboarding de compass-harness."""

from pathlib import Path
import pytest

from compass_harness.core.installer import (
    InstallationPlan,
    InstallationResult,
    SymlinkSpec,
    apply_installation,
    plan_installation,
)
from compass_harness.core.renderer import ProjectConfig


def test_plan_installation_structure_and_conflicts(tmp_path: Path) -> None:
    config = ProjectConfig(
        project_name="demo-project",
        project_goal="Demo goal",
        tech_stack="python",
        target_assistants=("antigravity",),
    )

    plan = plan_installation(tmp_path, config)

    assert isinstance(plan, InstallationPlan)
    assert len(list(tmp_path.iterdir())) == 0
    assert len(plan.files_to_create) == 13
    assert "AGENTS.md" in plan.files_to_create
    assert "CLAUDE.md" not in plan.files_to_create
    assert plan.existing_conflicts == ()
    assert len(plan.symlinks_to_create) == 5
    for symlink in plan.symlinks_to_create:
        assert symlink.link_path.startswith(".agents/skills/")
        assert symlink.target_path.startswith(".compass/skills/")

    config_claude = ProjectConfig(
        project_name="demo-project",
        project_goal="Demo goal",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )
    plan_claude = plan_installation(tmp_path, config_claude)
    assert len(plan_claude.files_to_create) == 14
    assert "CLAUDE.md" in plan_claude.files_to_create
    assert len(plan_claude.symlinks_to_create) == 10
    link_paths = {s.link_path for s in plan_claude.symlinks_to_create}
    assert ".agents/skills/tdd" in link_paths
    assert ".claude/skills/tdd" in link_paths

    existing_agents = tmp_path / "AGENTS.md"
    existing_agents.write_text("# Existing Agents\n", encoding="utf-8")

    plan_with_conflict = plan_installation(tmp_path, config)
    assert "AGENTS.md" in plan_with_conflict.existing_conflicts
    assert "AGENTS.md" not in plan_with_conflict.files_to_create


def test_apply_installation_writes_bundle_and_creates_symlinks(tmp_path: Path) -> None:
    config = ProjectConfig(
        project_name="demo-project",
        project_goal="Demo goal",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )

    result = apply_installation(tmp_path, config)

    assert isinstance(result, InstallationResult)
    assert len(result.written_files) == 14
    assert "AGENTS.md" in result.written_files
    assert "CLAUDE.md" in result.written_files
    assert len(result.skipped_files) == 0

    assert (tmp_path / "docs/brain/modules").is_dir()
    assert (tmp_path / "specs").is_dir()
    assert (tmp_path / "guides").is_dir()

    skills = ("tdd", "project-architect", "sdd-workflow", "mentor-guide", "ui-design")
    for assistant_dir in (".agents/skills", ".claude/skills"):
        for skill in skills:
            skill_link = tmp_path / assistant_dir / skill
            assert skill_link.is_symlink()
            target = tmp_path / ".compass/skills" / skill
            assert skill_link.resolve() == target.resolve()

    tdd_skill_content = (tmp_path / ".agents/skills/tdd/SKILL.md").read_text(encoding="utf-8")
    assert "name: tdd" in tdd_skill_content
    claude_tdd_skill_content = (tmp_path / ".claude/skills/tdd/SKILL.md").read_text(encoding="utf-8")
    assert "name: tdd" in claude_tdd_skill_content


def test_apply_installation_overwrite_protection_and_force(tmp_path: Path) -> None:
    agents_file = tmp_path / "AGENTS.md"
    custom_content = "# Custom AGENTS content\n"
    agents_file.write_text(custom_content, encoding="utf-8")

    config = ProjectConfig(
        project_name="demo-project",
        project_goal="Demo goal",
        tech_stack="python",
        target_assistants=("antigravity",),
    )

    result_no_force = apply_installation(tmp_path, config, force=False)
    assert "AGENTS.md" in result_no_force.skipped_files
    assert "AGENTS.md" not in result_no_force.written_files
    assert agents_file.read_text(encoding="utf-8") == custom_content

    result_force = apply_installation(tmp_path, config, force=True)
    assert "AGENTS.md" in result_force.written_files
    assert "AGENTS.md" not in result_force.skipped_files
    assert agents_file.read_text(encoding="utf-8") != custom_content
    assert "demo-project" in agents_file.read_text(encoding="utf-8")


def test_plan_and_apply_installation_never_follow_external_or_broken_symlinks(
    tmp_path: Path,
) -> None:
    outside_existing = tmp_path.parent / f"{tmp_path.name}-outside-agents.md"
    outside_existing.write_text("# EXTERNAL_AGENTS\n", encoding="utf-8")
    outside_missing = tmp_path.parent / f"{tmp_path.name}-outside-claude.md"
    assert not outside_missing.exists()
    (tmp_path / "AGENTS.md").symlink_to(outside_existing)
    (tmp_path / "CLAUDE.md").symlink_to(outside_missing)
    config = ProjectConfig(
        project_name="install-symlink",
        project_goal="No seguir symlinks al instalar",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )

    plan = plan_installation(tmp_path, config)
    assert "AGENTS.md" in plan.existing_conflicts
    assert "CLAUDE.md" in plan.existing_conflicts
    assert "AGENTS.md" not in plan.files_to_create
    assert "CLAUDE.md" not in plan.files_to_create

    for force in (False, True):
        result = apply_installation(tmp_path, config, force=force)
        assert "AGENTS.md" not in result.written_files
        assert "CLAUDE.md" not in result.written_files
        assert outside_existing.read_text(encoding="utf-8") == "# EXTERNAL_AGENTS\n"
        assert not outside_missing.exists()
        assert (tmp_path / "AGENTS.md").is_symlink()
        assert (tmp_path / "CLAUDE.md").is_symlink()


def test_apply_installation_persists_managed_hashes_for_clean_non_default_install(tmp_path: Path) -> None:
    import hashlib
    import json

    from compass_harness.core.renderer import render_project_bundle

    config = ProjectConfig(
        project_name="hash-demo",
        project_goal="Guardar huellas reales",
        tech_stack="typescript",
        domain="Diseno editorial",
        architecture_style="layered",
        target_assistants=("claude", "cursor"),
        test_command="npm test",
        lint_command="npm run lint",
        e2e_command="npx playwright test",
    )

    result = apply_installation(tmp_path, config)

    config_path = tmp_path / ".compass" / "config.json"
    assert config_path.is_file()
    assert "AGENTS.md" in result.written_files
    assert "CLAUDE.md" in result.written_files
    data = json.loads(config_path.read_text(encoding="utf-8"))
    assert data["project_name"] == "hash-demo"
    assert data["e2e_command"] == "npx playwright test"

    hashes = data["managed_file_hashes"]
    bundle = render_project_bundle(config)
    expected_paths = {
        "AGENTS.md",
        ".compass/skills/tdd/SKILL.md",
        ".compass/skills/project-architect/SKILL.md",
        ".compass/skills/sdd-workflow/SKILL.md",
        ".compass/skills/mentor-guide/SKILL.md",
        ".compass/skills/ui-design/SKILL.md",
    }
    assert set(hashes) == expected_paths
    for path in expected_paths:
        expected = hashlib.sha256(bundle[path].encode("utf-8")).hexdigest()
        assert hashes[path] == expected
    assert "CLAUDE.md" not in hashes
    assert ".compass/skills/tdd/tests.md" not in hashes
    assert ".compass/skills/tdd/mocking.md" not in hashes
    assert all("docs/brain" not in path and not path.startswith("specs/") and not path.startswith("guides/") for path in hashes)


def test_plan_installation_does_not_write_config_or_hashes(tmp_path: Path) -> None:
    config = ProjectConfig("preview-hashes", "No mutar", "python")
    plan = plan_installation(tmp_path, config)
    assert len(plan.files_to_create) == 13
    assert not (tmp_path / ".compass").exists()


def test_apply_installation_skips_custom_conflict_without_recording_it(tmp_path: Path) -> None:
    import json

    custom_agents = "# Custom AGENTS content\n"
    (tmp_path / "AGENTS.md").write_text(custom_agents, encoding="utf-8")
    config = ProjectConfig("conflict-hashes", "Conservar conflicto", "python")

    result = apply_installation(tmp_path, config, force=False)

    assert "AGENTS.md" in result.skipped_files
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == custom_agents
    data = json.loads((tmp_path / ".compass" / "config.json").read_text(encoding="utf-8"))
    assert "AGENTS.md" not in data["managed_file_hashes"]
    assert len(data["managed_file_hashes"]) == 5


def test_apply_installation_adopts_identical_skipped_template_without_rewriting(tmp_path: Path) -> None:
    import hashlib
    import json

    from compass_harness.core.renderer import render_project_bundle

    config = ProjectConfig("identical-hashes", "Adoptar identicos", "python")
    bundle = render_project_bundle(config)
    agents_file = tmp_path / "AGENTS.md"
    agents_file.write_text(bundle["AGENTS.md"], encoding="utf-8")

    result = apply_installation(tmp_path, config, force=False)

    assert "AGENTS.md" in result.skipped_files
    assert "AGENTS.md" not in result.written_files
    assert agents_file.read_text(encoding="utf-8") == bundle["AGENTS.md"]
    data = json.loads((tmp_path / ".compass" / "config.json").read_text(encoding="utf-8"))
    assert data["managed_file_hashes"]["AGENTS.md"] == hashlib.sha256(
        bundle["AGENTS.md"].encode("utf-8")
    ).hexdigest()


def test_apply_installation_second_pass_writes_nothing_and_recreates_no_links(tmp_path: Path) -> None:
    import os

    config = ProjectConfig(
        project_name="idempotent-install",
        project_goal="Segunda pasada silenciosa",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )
    first = apply_installation(tmp_path, config)
    assert first.written_files
    config_bytes = (tmp_path / ".compass" / "config.json").read_bytes()
    symlinks = [p for p in tmp_path.rglob("*") if p.is_symlink()]
    before = {
        p.relative_to(tmp_path).as_posix(): (os.readlink(p), p.lstat().st_ino)
        for p in symlinks
    }

    second = apply_installation(tmp_path, config)

    assert second.written_files == ()
    assert second.skipped_files
    assert second.created_symlinks == ()
    assert second.config_saved is False
    assert (tmp_path / ".compass" / "config.json").read_bytes() == config_bytes
    after = {
        p.relative_to(tmp_path).as_posix(): (os.readlink(p), p.lstat().st_ino)
        for p in symlinks
    }
    assert after == before


def test_cli_init_phase_1_greenfield_and_brownfield(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from compass_harness.cli import app

    runner = CliRunner()

    greenfield_dir = tmp_path / "gf"
    greenfield_dir.mkdir()
    result_gf = runner.invoke(app, ["init", "--path", str(greenfield_dir)])
    assert result_gf.exit_code == 0
    assert len(list(greenfield_dir.iterdir())) == 0
    assert "COMPASS_ONBOARDING_REQUIRED" in result_gf.stdout
    assert "GREENFIELD" in result_gf.stdout.upper()
    assert "--preview" in result_gf.stdout

    brownfield_dir = tmp_path / "bf"
    brownfield_dir.mkdir()
    (brownfield_dir / "app.py").write_text("print('hello')\n", encoding="utf-8")
    result_bf = runner.invoke(app, ["init", "--path", str(brownfield_dir)])
    assert result_bf.exit_code == 0
    assert "COMPASS_ONBOARDING_REQUIRED" in result_bf.stdout
    assert "BROWNFIELD" in result_bf.stdout.upper()
    assert "--preview" in result_bf.stdout


def test_cli_init_phase_2_preview_mode(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from compass_harness.cli import app

    runner = CliRunner()
    preview_dir = tmp_path / "preview"
    preview_dir.mkdir()

    result = runner.invoke(
        app,
        [
            "init",
            "--path",
            str(preview_dir),
            "--name",
            "demo",
            "--goal",
            "Demo",
            "--assistants",
            "antigravity,claude",
            "--preview",
        ],
    )
    assert result.exit_code == 0
    assert len(list(preview_dir.iterdir())) == 0
    assert "COMPASS_ONBOARDING_PLAN" in result.stdout
    assert ".agents/skills/tdd" in result.stdout
    assert ".claude/skills/tdd" in result.stdout
    assert "--apply" in result.stdout


def test_cli_init_mutual_exclusion_preview_and_apply(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from compass_harness.cli import app

    runner = CliRunner()
    result = runner.invoke(app, ["init", "--path", str(tmp_path), "--preview", "--apply"])
    assert result.exit_code != 0


def test_cli_init_phase_3_apply_end_to_end(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from compass_harness.cli import app

    runner = CliRunner()
    target_dir = tmp_path / "applied"
    target_dir.mkdir()

    result = runner.invoke(
        app,
        [
            "init",
            "--path",
            str(target_dir),
            "--name",
            "demo",
            "--goal",
            "Demo",
            "--assistants",
            "antigravity,claude,cursor",
            "--e2e-cmd",
            "npx playwright test",
            "--apply",
        ],
    )
    assert result.exit_code == 0
    assert "COMPASS_ONBOARDING_APPLIED" in result.stdout
    assert (target_dir / "AGENTS.md").is_file()
    assert (target_dir / "CLAUDE.md").is_file()
    assert (target_dir / "docs/brain/architecture.md").is_file()

    arch_content = (target_dir / "docs/brain/architecture.md").read_text(encoding="utf-8")
    assert "npx playwright test" in arch_content

    for assistant_dir in (".agents/skills", ".claude/skills", ".cursor/skills"):
        for skill in ("tdd", "project-architect", "sdd-workflow", "mentor-guide", "ui-design"):
            skill_path = target_dir / assistant_dir / skill
            assert skill_path.is_symlink()
            assert (skill_path / "SKILL.md").is_file()


def test_cli_init_phase_3_overwrite_protection_and_force(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from compass_harness.cli import app

    runner = CliRunner()
    target_dir = tmp_path / "overwrite_test"
    target_dir.mkdir()

    result_initial = runner.invoke(
        app,
        [
            "init",
            "--path",
            str(target_dir),
            "--name",
            "demo",
            "--goal",
            "Demo",
            "--apply",
        ],
    )
    assert result_initial.exit_code == 0

    custom_text = "# Custom modifications preserved\n"
    agents_file = target_dir / "AGENTS.md"
    agents_file.write_text(custom_text, encoding="utf-8")

    result_no_force = runner.invoke(
        app,
        [
            "init",
            "--path",
            str(target_dir),
            "--name",
            "demo",
            "--goal",
            "Demo",
            "--apply",
        ],
    )
    assert result_no_force.exit_code == 0
    assert agents_file.read_text(encoding="utf-8") == custom_text
    assert "[SKIPPED] AGENTS.md" in result_no_force.stdout

    result_force = runner.invoke(
        app,
        [
            "init",
            "--path",
            str(target_dir),
            "--name",
            "demo",
            "--goal",
            "Demo",
            "--apply",
            "--force",
        ],
    )
    assert result_force.exit_code == 0
    assert agents_file.read_text(encoding="utf-8") != custom_text
    assert "[WRITTEN] AGENTS.md" in result_force.stdout
