"""Tests para avisos de preparacion del proyecto antes de delegar (Spec 11)."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from compass_harness.cli import app
from compass_harness.core.installer import apply_installation
from compass_harness.core.renderer import ProjectConfig
from compass_harness.core.verifier import (
    verify_harness,
)


@pytest.fixture
def initialized_project(tmp_path: Path) -> Path:
    """Proyecto inicializado con comandos por defecto que coinciden con arquitectura."""
    config = ProjectConfig(
        project_name="demo-prep",
        project_goal="Probar avisos de preparacion",
        tech_stack="python",
        target_assistants=("antigravity",),
        test_command="pytest",
        lint_command="ruff check",
        e2e_command="N/A",
    )
    apply_installation(tmp_path, config)
    return tmp_path


def _write_config(root: Path, data: object) -> None:
    compass_dir = root / ".compass"
    compass_dir.mkdir(parents=True, exist_ok=True)
    config_path = compass_dir / "config.json"
    if isinstance(data, dict) and config_path.is_file():
        try:
            existing = json.loads(config_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            existing = {}
        if isinstance(existing, dict):
            merged = dict(existing)
            merged.update(data)
            data = merged
    config_path.write_text(json.dumps(data), encoding="utf-8")


def _preparation_warnings(report):
    return [
        warning
        for warning in report.warnings
        if not warning.code.startswith("TEMPLATE_")
    ]


def _matching_config() -> dict[str, object]:
    return {
        "test_command": "pytest",
        "lint_command": "ruff check",
        "e2e_command": "N/A",
    }


def _update_config_commands(root: Path, **commands: str) -> None:
    """Actualiza solo comandos conservando los campos de instalacion."""
    config_path = root / ".compass" / "config.json"
    data: dict[str, object] = {}
    if config_path.is_file():
        data = json.loads(config_path.read_text(encoding="utf-8"))
    data.update(commands)
    _write_config(root, data)


def test_verify_harness_warns_on_explicit_command_drift_without_echoing_values(
    initialized_project: Path,
) -> None:
    """Detecta discrepancia en tests, lint y navegador via warnings sin afectar passed."""
    _write_config(
        initialized_project,
        {
            "test_command": "json-test-secret-value",
            "lint_command": "json-lint-secret-value",
            "e2e_command": "json-e2e-secret-value",
        },
    )

    report = verify_harness(initialized_project)

    assert report.passed is True
    assert report.issues == ()
    prep = _preparation_warnings(report)
    assert len(prep) == 3
    assert all(warning.code == "COMMAND_DRIFT" for warning in prep)
    messages = "\n".join(warning.message for warning in report.warnings)
    assert "json-test-secret-value" not in messages
    assert "json-lint-secret-value" not in messages
    assert "json-e2e-secret-value" not in messages
    assert "pytest" not in messages
    assert "ruff check" not in messages


def test_verify_harness_has_no_warnings_when_commands_match(initialized_project: Path) -> None:
    """No emite avisos cuando config.json y architecture.md coinciden."""
    _write_config(initialized_project, _matching_config())

    report = verify_harness(initialized_project)

    assert report.warnings == ()
    assert report.passed is True


def test_verify_harness_accepts_na_declared_in_both_sources(initialized_project: Path) -> None:
    """N/A declarado en ambos lados es valido tambien con diferencias de formato o caja."""
    _write_config(
        initialized_project,
        {
            "test_command": "pytest",
            "lint_command": "ruff check",
            "e2e_command": "n/a",
        },
    )

    report = verify_harness(initialized_project)

    assert _preparation_warnings(report) == []
    assert report.passed is True


def test_preparation_warnings_are_optional_when_config_is_absent(initialized_project: Path) -> None:
    """Ausencia de .compass/config.json no genera aviso y la arquitectura se extrae igual."""
    config_file = initialized_project / ".compass" / "config.json"
    if config_file.exists():
        config_file.unlink()
    assert not config_file.exists()

    assert verify_harness(initialized_project).warnings == ()


def test_preparation_warnings_are_optional_when_architecture_is_absent(tmp_path: Path) -> None:
    """Ausencia de architecture.md no genera aviso aunque exista config.json."""
    _write_config(tmp_path, _matching_config())

    warnings = verify_harness(tmp_path).warnings

    assert warnings == ()


def test_preparation_warnings_ignore_fenced_code_declarations(
    initialized_project: Path,
) -> None:
    """Declaraciones dentro de bloques ``` o ~~~ se ignoran."""
    _write_config(initialized_project, _matching_config())
    architecture = initialized_project / "docs" / "brain" / "architecture.md"
    architecture.write_text(
        architecture.read_text(encoding="utf-8")
        + "\n```markdown\n- **Static / Lint Gate**: `eslint .`\n```\n"
        + "\n~~~markdown\n- **Unit & Integration Tests (In-Loop TDD)**: `npm test`\n~~~\n",
        encoding="utf-8",
    )

    warnings = verify_harness(initialized_project).warnings

    assert warnings == ()


def test_preparation_warnings_handle_invalid_config_without_echoing_data(
    initialized_project: Path,
) -> None:
    """JSON invalido genera aviso acotado sin incluir el contenido del archivo."""
    config_path = initialized_project / ".compass" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        '{"test_command": "SECRET_JSON_COMMAND_VALUE"',
        encoding="utf-8",
    )

    report = verify_harness(initialized_project)

    assert report.passed is True
    assert report.issues == ()
    assert len(report.warnings) >= 1
    assert all(
        "SECRET_JSON_COMMAND_VALUE" not in warning.message
        for warning in report.warnings
    )


def test_preparation_warnings_handle_non_utf8_sources_without_echoing_data(
    initialized_project: Path,
) -> None:
    """Fuentes ilegibles en UTF-8 generan aviso acotado sin datos crudos."""
    architecture = initialized_project / "docs" / "brain" / "architecture.md"
    architecture.write_bytes(b"\xff\xfeSECRET_BYTES_VALUE\x00")

    report = verify_harness(initialized_project)

    assert report.passed is True
    assert report.issues == ()
    assert len(report.warnings) >= 1
    assert all(
        "SECRET_BYTES_VALUE" not in warning.message
        for warning in report.warnings
    )


def test_preparation_warnings_filter_external_symlink_reads(
    initialized_project: Path,
) -> None:
    """No lee config.json si es un symlink que sale de la raiz del proyecto."""
    outside = initialized_project.parent / f"{initialized_project.name}-outside-config.json"
    outside.write_text(
        json.dumps({"test_command": "EXTERNAL_SECRET_COMMAND"}),
        encoding="utf-8",
    )
    config_path = initialized_project / ".compass" / "config.json"
    if config_path.exists():
        config_path.unlink()
    config_path.symlink_to(outside)

    report = verify_harness(initialized_project)

    assert report.warnings == ()
    assert all(
        "EXTERNAL_SECRET_COMMAND" not in warning.message
        for warning in report.warnings
    )


def test_cli_check_shows_command_drift_warning_and_keeps_exit_zero(
    initialized_project: Path,
) -> None:
    """compass check muestra el aviso y mantiene codigo 0 si no hay issues."""
    _write_config(initialized_project, {"test_command": "cli-secret-test-command"})
    runner = CliRunner()

    result = runner.invoke(app, ["check", "--path", str(initialized_project)])

    assert result.exit_code == 0
    assert "=== COMPASS_CHECK_PASSED ===" in result.output
    assert "[COMMAND_DRIFT]" in result.output
    assert "cli-secret-test-command" not in result.output


def test_cli_check_shows_warnings_even_when_previous_issues_fail(
    initialized_project: Path,
) -> None:
    """Un fallo previo no oculta los avisos y el codigo de salida sigue siendo 1."""
    _write_config(initialized_project, {"lint_command": "cli-secret-lint-command"})
    handoff_file = initialized_project / "docs" / "brain" / "handoff.md"
    handoff_file.write_text("\n".join([f"line {i}" for i in range(35)]) + "\n", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(app, ["check", "--path", str(initialized_project)])

    assert result.exit_code == 1
    assert "=== COMPASS_CHECK_FAILED ===" in result.output
    assert "[BUDGET_EXCEEDED]" in result.output
    assert "[COMMAND_DRIFT]" in result.output
    assert "cli-secret-lint-command" not in result.output


def test_npm_scripts_checked_locally_without_config_or_execution(initialized_project: Path) -> None:
    root = initialized_project
    _update_config_commands(root, test_command="npm test")
    arch = root / "docs/brain/architecture.md"
    arch.write_text(
        "Unit & Integration Tests: `npm test`\n"
        "Frontend Static: `npm --prefix web run lint && npm --prefix web run types`\n"
        "Extra Check: `cd frontend && npm run build`\n"
    )
    for directory in ["web", "frontend"]:
        (root / directory).mkdir()
        (root / directory / "package.json").write_text('{"scripts":{"lint":"touch marker"}}')
    report = verify_harness(root)
    assert report.passed
    assert sorted(w.code for w in _preparation_warnings(report)) == [
        "NPM_MANIFEST_MISSING", "NPM_SCRIPT_MISSING", "NPM_SCRIPT_MISSING"
    ]
    for folder in [root, root / "web", root / "frontend"]:
        (folder / "package.json").write_text(json.dumps({
            "scripts": {s: "touch marker" for s in ("test", "lint", "types", "build")}
        }))
    assert _preparation_warnings(verify_harness(root)) == []
    assert not list(root.rglob("marker"))


def test_node_python_defaults_warning_is_only_a_hint(initialized_project: Path) -> None:
    root = initialized_project
    (root / "package.json").write_text("{}")
    report = verify_harness(root)
    assert report.passed
    assert [w.code for w in report.warnings] == ["CHECK_STACK_MISMATCH"]
    (root / "backend").mkdir()
    (root / "backend/pyproject.toml").write_text("")
    assert verify_harness(root).warnings == ()


def test_manifest_outside_root_or_invalid_does_not_break_check(initialized_project: Path) -> None:
    root = initialized_project
    (root / "docs/brain/architecture.md").write_text("Static / Lint Gate: `npm run lint`")
    package = root / "package.json"
    package.write_text("invalid SECRET")
    report = verify_harness(root)
    assert report.passed and report.warnings and "SECRET" not in repr(report.warnings)
    outside = root.parent / (root.name + ".json")
    outside.write_text('{"scripts":{"lint":"secret"}}')
    package.unlink()
    package.symlink_to(outside)
    report = verify_harness(root)
    assert report.passed and report.warnings and "secret" not in repr(report.warnings)


@pytest.mark.parametrize("line", [
    "- **E2E / Browser UI Tests (Optional)**: `npx playwright test` (solo UI)",
    "- **E2E / Browser UI Tests:** `npx playwright test`",
])
def test_browser_annotations_preserve_agent_eyes_and_drift(initialized_project, line):
    _write_config(initialized_project, _matching_config())
    (initialized_project / "docs/brain/architecture.md").write_text(
        line + "\n- **Unit & Integration Tests**: `pytest -q` (rápido)\n"
    )
    report = verify_harness(initialized_project)
    assert report.has_agent_eyes
    assert [w.code for w in _preparation_warnings(report)] == ["COMMAND_DRIFT", "COMMAND_DRIFT"]


@pytest.mark.parametrize("command", [
    "pytest && cd frontend && npm test",
    "cd backend && pytest && cd ../frontend && npm run lint",
])
def test_unknown_shell_context_cannot_imply_missing_manifest(initialized_project, command):
    _update_config_commands(initialized_project, test_command=command)
    (initialized_project / "frontend").mkdir()
    (initialized_project / "frontend/package.json").write_text(
        '{"scripts":{"test":"vitest", "lint":"eslint"}}'
    )
    (initialized_project / "docs/brain/architecture.md").write_text(
        f"Unit & Integration Tests: `{command}`"
    )
    assert _preparation_warnings(verify_harness(initialized_project)) == []


@pytest.mark.parametrize("line", [
    "**E2E / Browser UI Tests:**", "E2E / Browser UI Tests:  ", "E2E / Browser UI Tests: `  `",
])
def test_empty_browser_declaration_does_not_activate_agent_eyes(initialized_project, line):
    _write_config(initialized_project, _matching_config())
    (initialized_project / "docs/brain/architecture.md").write_text(line)
    report = verify_harness(initialized_project)
    assert not report.has_agent_eyes
    assert report.warnings == ()
