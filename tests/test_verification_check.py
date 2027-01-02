"""Tests para el motor de auditoria y verificacion de compass-harness."""

from pathlib import Path
import shutil
import pytest
from typer.testing import CliRunner

from compass_harness.cli import app
from compass_harness.core.installer import apply_installation
from compass_harness.core.renderer import ProjectConfig
from compass_harness.core.verifier import (
    CheckIssue,
    HarnessReport,
    SpecProgress,
    verify_harness,
)


@pytest.fixture
def initialized_project(tmp_path: Path) -> Path:
    """Fixture que crea un proyecto inicializado de forma valida."""
    config = ProjectConfig(
        project_name="demo-harness",
        project_goal="Probar motor de verificacion",
        tech_stack="python",
        target_assistants=("antigravity",),
    )
    apply_installation(tmp_path, config)
    return tmp_path


def test_verify_harness_passes_on_healthy_initialized_project(initialized_project: Path) -> None:
    """Un proyecto recien inicializado debe superar todas las comprobaciones."""
    report = verify_harness(initialized_project)

    assert isinstance(report, HarnessReport)
    assert report.is_installed is True
    assert report.passed is True
    assert report.issues == ()
    assert len(report.present_brain_files) == 5
    assert report.missing_brain_files == ()
    assert "tdd" in report.installed_skills
    assert ".agents/skills/tdd" in report.active_symlinks
    assert report.broken_symlinks == ()


def test_verify_harness_fails_on_empty_uninitialized_directory(tmp_path: Path) -> None:
    """Un directorio vacio debe detectarse como no instalado y listar archivos del cerebro faltantes."""
    report = verify_harness(tmp_path)

    assert report.is_installed is False
    assert report.passed is False
    assert len(report.missing_brain_files) == 5
    missing_codes = [issue.code for issue in report.issues]
    assert all(code == "MISSING_BRAIN_FILE" for code in missing_codes)
    assert len(report.issues) == 5


def test_verify_harness_detects_context_budget_exceeded(initialized_project: Path) -> None:
    """Detecta archivos que sobrepasan el presupuesto maximo de lineas."""
    agents_file = initialized_project / "AGENTS.md"
    agents_file.write_text("\n".join([f"line {i}" for i in range(105)]) + "\n", encoding="utf-8")

    handoff_file = initialized_project / "docs/brain/handoff.md"
    handoff_file.write_text("\n".join([f"line {i}" for i in range(35)]) + "\n", encoding="utf-8")

    report = verify_harness(initialized_project)

    assert report.passed is False
    budget_issues = [issue for issue in report.issues if issue.code == "BUDGET_EXCEEDED"]
    assert len(budget_issues) == 2
    paths = {issue.path for issue in budget_issues}
    assert "AGENTS.md" in paths
    assert "docs/brain/handoff.md" in paths


def test_verify_harness_detects_adr_index_bloat(initialized_project: Path) -> None:
    """Detecta inflacion en docs/brain/index.md si lista multiples decisiones individuales."""
    index_file = initialized_project / "docs/brain/index.md"
    bloated_content = (
        "# Cerebro\n\n"
        "- [decisions/index.md](decisions/index.md)\n"
        "- [decisions/0001-first.md](decisions/0001-first.md)\n"
        "- [decisions/0002-second.md](decisions/0002-second.md)\n"
    )
    index_file.write_text(bloated_content, encoding="utf-8")

    report = verify_harness(initialized_project)

    assert report.passed is False
    adr_issues = [issue for issue in report.issues if issue.code == "ADR_INDEX_BLOAT"]
    assert len(adr_issues) == 1
    assert adr_issues[0].path == "docs/brain/index.md"


def test_verify_harness_detects_broken_symlinks(initialized_project: Path) -> None:
    """Detecta enlaces simbolicos rotos si el destino de la skill desaparece."""
    skill_target = initialized_project / ".compass/skills/tdd"
    shutil.rmtree(skill_target)

    report = verify_harness(initialized_project)

    assert report.passed is False
    assert ".agents/skills/tdd" in report.broken_symlinks
    symlink_issues = [issue for issue in report.issues if issue.code == "BROKEN_SYMLINK"]
    assert len(symlink_issues) == 1
    assert symlink_issues[0].path == ".agents/skills/tdd"


def test_verify_harness_detects_missing_observed_proof_in_completed_tasks(
    initialized_project: Path,
) -> None:
    """Detecta tareas marcadas [x] que carecen de prueba observada o mantienen *(Pendiente)*."""
    spec_dir = initialized_project / "specs" / "01-demo"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (spec_dir / "plan.md").write_text("# Plan\n", encoding="utf-8")

    tasks_content = (
        "# Tasks\n\n"
        "- [x] **Tarea 1: Demo completada sin prueba**\n"
        "  - Detalle previo.\n"
        "  - **Prueba Observada**: *(Pendiente)*\n\n"
        "- [ ] **Tarea 2: Demo pendiente**\n"
        "  - Detalle pendiente.\n"
        "  - **Prueba Observada**: *(Pendiente)*\n"
    )
    (spec_dir / "tasks.md").write_text(tasks_content, encoding="utf-8")

    report = verify_harness(initialized_project)

    assert report.passed is False
    assert len(report.specs_progress) == 1
    progress = report.specs_progress[0]
    assert progress.spec_id == "01-demo"
    assert progress.has_spec_md is True
    assert progress.has_plan_md is True
    assert progress.has_tasks_md is True
    assert progress.total_tasks == 2
    assert progress.completed_tasks == 1
    assert len(progress.tasks_missing_proof) == 1
    assert "Tarea 1" in progress.tasks_missing_proof[0]

    proof_issues = [issue for issue in report.issues if issue.code == "MISSING_OBSERVED_PROOF"]
    assert len(proof_issues) == 1
    assert proof_issues[0].path == "specs/01-demo/tasks.md"


def test_verify_harness_fails_when_completed_task_has_no_observed_proof_keyword(
    initialized_project: Path,
) -> None:
    """Detecta tareas marcadas [x] que no incluyen la seccion de Prueba Observada."""
    spec_dir = initialized_project / "specs" / "01-demo"
    spec_dir.mkdir(parents=True)
    (spec_dir / "tasks.md").write_text(
        "# Tasks\n\n- [x] **Tarea 1: Sin seccion de prueba**\n  - Detalle.\n",
        encoding="utf-8",
    )

    report = verify_harness(initialized_project)

    assert report.passed is False
    proof_issues = [issue for issue in report.issues if issue.code == "MISSING_OBSERVED_PROOF"]
    assert len(proof_issues) == 1
    assert len(report.specs_progress[0].tasks_missing_proof) == 1


def test_verify_harness_passes_when_completed_tasks_have_real_observed_proof(
    initialized_project: Path,
) -> None:
    """Supera la comprobacion cuando todas las tareas [x] contienen salida real de prueba observada."""
    spec_dir = initialized_project / "specs" / "01-demo"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (spec_dir / "plan.md").write_text("# Plan\n", encoding="utf-8")

    valid_tasks = (
        "# Tasks\n\n"
        "- [x] **Tarea 1: Demo completada con prueba real**\n"
        "  - Detalle previo.\n"
        "  - **Prueba Observada**:\n"
        "    ```bash\n"
        "    pytest tests/test_demo.py\n"
        "    ```\n"
        "    Salida: 1 passed in 0.01s\n\n"
        "- [ ] **Tarea 2: Demo pendiente legitima**\n"
        "  - Detalle.\n"
        "  - **Prueba Observada**: *(Pendiente)*\n"
    )
    (spec_dir / "tasks.md").write_text(valid_tasks, encoding="utf-8")

    report = verify_harness(initialized_project)

    assert report.passed is True
    assert report.issues == ()
    assert len(report.specs_progress) == 1
    progress = report.specs_progress[0]
    assert progress.total_tasks == 2
    assert progress.completed_tasks == 1
    assert progress.tasks_missing_proof == ()


def test_core_reexports_verifier_symbols() -> None:
    """Verifica que compass_harness.core reexporte todos los simbolos publicos del verificador."""
    from compass_harness.core import (
        CheckIssue as CoreCheckIssue,
        HarnessReport as CoreHarnessReport,
        SpecProgress as CoreSpecProgress,
        verify_harness as core_verify_harness,
    )

    assert CoreCheckIssue is CheckIssue
    assert CoreHarnessReport is HarnessReport
    assert CoreSpecProgress is SpecProgress
    assert core_verify_harness is verify_harness


def test_cli_status_command_reports_healthy_and_specs_progress(
    initialized_project: Path,
) -> None:
    """Verifica el subcomando 'compass status' con progreso de specs en modo healthy."""
    spec_dir = initialized_project / "specs" / "01-demo"
    spec_dir.mkdir(parents=True)
    valid_tasks = (
        "# Tasks\n\n"
        "- [x] **Tarea 1: Demo completada**\n"
        "  - Detalle.\n"
        "  - **Prueba Observada**:\n"
        "    Salida: ok\n\n"
        "- [ ] **Tarea 2: Demo pendiente**\n"
        "  - Detalle.\n"
        "  - **Prueba Observada**: *(Pendiente)*\n"
    )
    (spec_dir / "tasks.md").write_text(valid_tasks, encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(app, ["status", "--path", str(initialized_project)])

    assert result.exit_code == 0
    assert "=== COMPASS_STATUS ===" in result.output
    assert "HEALTHY" in result.output
    assert "01-demo: 1/2 tareas completadas" in result.output

    # Subdirectorios legacy en specs/ sin spec.md, plan.md ni tasks.md deben ignorarse
    legacy_dir = initialized_project / "specs" / "F-01-legacy"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "notes.txt").write_text("legacy notes\n", encoding="utf-8")
    result_after = runner.invoke(app, ["status", "--path", str(initialized_project)])
    assert "F-01-legacy" not in result_after.output


def test_cli_check_command_passes_on_healthy_project(
    initialized_project: Path,
) -> None:
    """Verifica que 'compass check' devuelva codigo 0 cuando no hay incidencias."""
    runner = CliRunner()
    result = runner.invoke(app, ["check", "--path", str(initialized_project)])

    assert result.exit_code == 0
    assert "=== COMPASS_CHECK_PASSED ===" in result.output


def test_cli_check_command_fails_on_broken_project(
    initialized_project: Path,
) -> None:
    """Verifica que 'compass check' devuelva codigo 1 e imprima las incidencias detectadas."""
    handoff_file = initialized_project / "docs/brain/handoff.md"
    handoff_file.write_text("\n".join([f"line {i}" for i in range(35)]) + "\n", encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(app, ["check", "--path", str(initialized_project)])

    assert result.exit_code == 1
    assert "=== COMPASS_CHECK_FAILED ===" in result.output
    assert "[BUDGET_EXCEEDED]" in result.output


def test_cli_dogfooding_on_compass_harness_repository() -> None:
    """Verifica que el propio repositorio de compass-harness supere la auditoria al 100%."""
    runner = CliRunner()
    check_result = runner.invoke(app, ["check", "--path", "/home/carlos/compass-harness"])

    assert check_result.exit_code == 0
    assert "=== COMPASS_CHECK_PASSED ===" in check_result.output

    status_result = runner.invoke(app, ["status", "--path", "/home/carlos/compass-harness"])
    assert status_result.exit_code == 0
    assert "=== COMPASS_STATUS ===" in status_result.output
    assert "HEALTHY" in status_result.output


def _read_json_file(path: Path) -> dict:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def _write_json_file(path: Path, data: dict) -> None:
    import json

    path.write_text(json.dumps(data), encoding="utf-8")


def _sha256_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _drift_warnings(report: HarnessReport) -> list[CheckIssue]:
    return [
        warning
        for warning in report.warnings
        if warning.code in {
            "TEMPLATE_OUTDATED",
            "TEMPLATE_CUSTOMIZED",
            "TEMPLATE_TRACKING_MISSING",
        }
    ]


def test_drift_row_current_content_silences_missing_or_stale_hash(initialized_project: Path) -> None:
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data.pop("managed_file_hashes", None)
    _write_json_file(config_path, data)
    report = verify_harness(initialized_project)
    assert report.passed is True
    assert _drift_warnings(report) == []

    data = _read_json_file(config_path)
    data["managed_file_hashes"] = {"AGENTS.md": "a" * 64}
    _write_json_file(config_path, data)
    report_stale = verify_harness(initialized_project)
    assert report_stale.passed is True
    assert _drift_warnings(report_stale) == []


def test_drift_row_outdated_when_disk_matches_previous_hash_not_render(
    initialized_project: Path,
) -> None:
    old_content = "# Version anterior del router\n"
    (initialized_project / "AGENTS.md").write_text(old_content, encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"]["AGENTS.md"] = _sha256_text(old_content)
    _write_json_file(config_path, data)

    report = verify_harness(initialized_project)

    assert report.passed is True
    drifts = _drift_warnings(report)
    assert [(w.code, w.path) for w in drifts] == [("TEMPLATE_OUTDATED", "AGENTS.md")]
    assert "compass update" in drifts[0].message.lower()


def test_drift_row_customized_when_disk_differs_from_previous_hash_and_render(
    initialized_project: Path,
) -> None:
    old_content = "# Version instalada\n"
    (initialized_project / "AGENTS.md").write_text("# Edicion propia local\n", encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"]["AGENTS.md"] = _sha256_text(old_content)
    _write_json_file(config_path, data)

    report = verify_harness(initialized_project)

    assert report.passed is True
    drifts = _drift_warnings(report)
    assert [(w.code, w.path) for w in drifts] == [("TEMPLATE_CUSTOMIZED", "AGENTS.md")]
    assert "conserva" in drifts[0].message.lower() or "conservar" in drifts[0].message.lower()


def test_drift_row_tracking_missing_without_valid_hash(initialized_project: Path) -> None:
    (initialized_project / "AGENTS.md").write_text("# Edicion sin huella\n", encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"].pop("AGENTS.md", None)
    _write_json_file(config_path, data)

    report = verify_harness(initialized_project)

    assert report.passed is True
    drifts = _drift_warnings(report)
    assert [(w.code, w.path) for w in drifts] == [("TEMPLATE_TRACKING_MISSING", "AGENTS.md")]
    assert "compass update --preview" in drifts[0].message.lower()


def test_drift_partial_invalid_hashes_and_field_are_treated_as_missing_reference(
    initialized_project: Path,
) -> None:
    (initialized_project / "AGENTS.md").write_text("# AGENTS local\n", encoding="utf-8")
    tdd_path = initialized_project / ".compass" / "skills" / "tdd" / "SKILL.md"
    tdd_path.write_text("# TDD local\n", encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"] = {
        "AGENTS.md": "NO-ES-SHA256",
        ".compass/skills/tdd/SKILL.md": "A" * 64,
    }
    _write_json_file(config_path, data)

    report = verify_harness(initialized_project)

    assert report.passed is True
    drifts = _drift_warnings(report)
    assert [(w.code, w.path) for w in drifts] == [
        ("TEMPLATE_TRACKING_MISSING", ".compass/skills/tdd/SKILL.md"),
        ("TEMPLATE_TRACKING_MISSING", "AGENTS.md"),
    ]
    assert all(w.code != "TEMPLATE_CUSTOMIZED" for w in drifts)

    data = _read_json_file(config_path)
    data["managed_file_hashes"] = "campo-invalido"
    _write_json_file(config_path, data)
    report_invalid_field = verify_harness(initialized_project)
    assert report_invalid_field.passed is True
    assert [w.code for w in _drift_warnings(report_invalid_field)] == [
        "TEMPLATE_TRACKING_MISSING",
        "TEMPLATE_TRACKING_MISSING",
    ]


def test_drift_warnings_are_stable_sorted_and_exclude_non_managed_assets(
    initialized_project: Path,
) -> None:
    (initialized_project / "AGENTS.md").write_text("# AGENTS local\n", encoding="utf-8")
    for rel in (
        ".compass/skills/sdd-workflow/SKILL.md",
        ".compass/skills/ui-design/SKILL.md",
    ):
        (initialized_project / rel).write_text("# Skill local\n", encoding="utf-8")
    (initialized_project / ".compass/skills/tdd/tests.md").write_text("# Aux local\n", encoding="utf-8")
    (initialized_project / ".compass/skills/tdd/mocking.md").write_text("# Aux local\n", encoding="utf-8")
    (initialized_project / "CLAUDE.md").write_text("# Puente local\n", encoding="utf-8")
    index = initialized_project / "docs" / "brain" / "index.md"
    index.write_text(index.read_text(encoding="utf-8") + "\nNota local.\n", encoding="utf-8")
    handoff = initialized_project / "docs" / "brain" / "handoff.md"
    handoff.write_text(handoff.read_text(encoding="utf-8") + "\nNota local.\n", encoding="utf-8")
    (initialized_project / "guides" / "extra.md").write_text("# Guia local\n", encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"] = {}
    _write_json_file(config_path, data)

    before_config = config_path.read_bytes()
    report = verify_harness(initialized_project)

    drifts = _drift_warnings(report)
    assert [(w.code, w.path) for w in drifts] == [
        ("TEMPLATE_TRACKING_MISSING", ".compass/skills/sdd-workflow/SKILL.md"),
        ("TEMPLATE_TRACKING_MISSING", ".compass/skills/ui-design/SKILL.md"),
        ("TEMPLATE_TRACKING_MISSING", "AGENTS.md"),
    ]
    assert [w.path for w in drifts] == sorted(w.path for w in drifts)
    assert len({w.path for w in drifts}) == len(drifts)
    assert report.passed is True
    assert config_path.read_bytes() == before_config


def test_drift_absent_on_uninstalled_project(tmp_path: Path) -> None:
    report = verify_harness(tmp_path)
    assert report.is_installed is False
    assert _drift_warnings(report) == []


def test_drift_uses_real_non_default_render_and_legacy_reconstruction(tmp_path: Path) -> None:
    from compass_harness.core.renderer import render_project_bundle

    custom_config = ProjectConfig(
        project_name="marca-propia",
        project_goal="Evitar renders genericos",
        tech_stack="html",
        target_assistants=("antigravity",),
    )
    apply_installation(tmp_path, custom_config)
    generic_agents = render_project_bundle(
        ProjectConfig("generic-project", "Evitar renders genericos", "html")
    )["AGENTS.md"]
    (tmp_path / "AGENTS.md").write_text(generic_agents, encoding="utf-8")
    config_path = tmp_path / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"].pop("AGENTS.md", None)
    _write_json_file(config_path, data)

    report = verify_harness(tmp_path)
    assert [(w.code, w.path) for w in _drift_warnings(report)] == [
        ("TEMPLATE_TRACKING_MISSING", "AGENTS.md")
    ]

    config_path.unlink()
    (tmp_path / "AGENTS.md").write_text("# Edicion legacy\n", encoding="utf-8")
    legacy_report = verify_harness(tmp_path)
    assert legacy_report.passed is True
    assert [(w.code, w.path) for w in _drift_warnings(legacy_report)] == [
        ("TEMPLATE_TRACKING_MISSING", "AGENTS.md")
    ]


def test_drift_invalid_config_keeps_single_diagnostic_and_does_not_infer_customization(
    initialized_project: Path,
) -> None:
    (initialized_project / "AGENTS.md").write_text("# Edicion local\n", encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    config_path.write_text('{"test_command": "SECRET_BROKEN_VALUE"', encoding="utf-8")

    report = verify_harness(initialized_project)

    assert report.passed is True
    invalid = [w for w in report.warnings if w.code == "INVALID_PREPARATION_DATA"]
    assert len(invalid) == 1
    assert all("SECRET_BROKEN_VALUE" not in w.message for w in report.warnings)
    drifts = _drift_warnings(report)
    assert all(w.code != "TEMPLATE_CUSTOMIZED" for w in drifts)
    assert ("TEMPLATE_TRACKING_MISSING", "AGENTS.md") in [(w.code, w.path) for w in drifts]


def test_drift_does_not_read_managed_symlink_outside_root(initialized_project: Path) -> None:
    outside = initialized_project.parent / f"{initialized_project.name}-outside-skill.md"
    outside.write_text("# EXTERNAL_SECRET_VISUAL\n", encoding="utf-8")
    skill_file = initialized_project / ".compass" / "skills" / "ui-design" / "SKILL.md"
    skill_file.unlink()
    skill_file.symlink_to(outside)

    report = verify_harness(initialized_project)

    assert report.passed is True
    assert all("EXTERNAL_SECRET_VISUAL" not in w.message for w in report.warnings)
    assert _drift_warnings(report) == []


@pytest.mark.parametrize(
    "rel_path",
    (".compass/skills/tdd/SKILL.md", "AGENTS.md"),
)
@pytest.mark.parametrize(
    ("keep_hash", "expected_code"),
    (
        (True, "TEMPLATE_CUSTOMIZED"),
        (False, "TEMPLATE_TRACKING_MISSING"),
    ),
)
def test_drift_non_utf8_managed_file_is_not_classified_as_missing(
    initialized_project: Path,
    rel_path: str,
    keep_hash: bool,
    expected_code: str,
) -> None:
    """Un archivo gestionado existente con bytes no UTF-8 nunca se trata como ausente."""
    target = initialized_project / rel_path
    target.write_bytes(b"\xff\xfe\x00 contenido no utf8\n")
    if not keep_hash:
        config_path = initialized_project / ".compass" / "config.json"
        data = _read_json_file(config_path)
        data["managed_file_hashes"].pop(rel_path, None)
        _write_json_file(config_path, data)

    report = verify_harness(initialized_project)

    assert report.passed is True
    drifts = _drift_warnings(report)
    assert [(w.code, w.path) for w in drifts] == [(expected_code, rel_path)]


def test_drift_ignores_synthetic_fallback_when_architecture_is_unreadable(
    initialized_project: Path,
) -> None:
    """Sin config.json y con architecture.md ilegible no se compara contra defaults sinteticos."""
    config_path = initialized_project / ".compass" / "config.json"
    config_path.unlink()
    (initialized_project / "AGENTS.md").write_text("# Edicion local\n", encoding="utf-8")
    architecture = initialized_project / "docs" / "brain" / "architecture.md"
    architecture.write_bytes(b"\xff\xfe no utf8 architecture")

    report = verify_harness(initialized_project)

    assert _drift_warnings(report) == []


def test_drift_accepts_crlf_file_as_current_without_warning(
    initialized_project: Path,
) -> None:
    """Un archivo en disco con CRLF frente al render con LF se considera al dia."""
    agents = initialized_project / "AGENTS.md"
    lf_content = agents.read_text(encoding="utf-8").replace("\r\n", "\n")
    agents.write_bytes(lf_content.replace("\n", "\r\n").encode("utf-8"))

    report = verify_harness(initialized_project)

    assert report.passed is True
    assert _drift_warnings(report) == []


def test_drift_does_not_follow_symlinked_architecture_fallback_outside_root(
    initialized_project: Path,
) -> None:
    """Un symlink externo en architecture.md no produce deriva contra defaults sinteticos."""
    config_path = initialized_project / ".compass" / "config.json"
    config_path.unlink()
    (initialized_project / "AGENTS.md").write_text("# Edicion local\n", encoding="utf-8")
    architecture = initialized_project / "docs" / "brain" / "architecture.md"
    outside = initialized_project.parent / f"{initialized_project.name}-arch-outside.md"
    outside.write_text("- **Unit & Integration Tests**: `pytest -q`\n", encoding="utf-8")
    architecture.unlink()
    architecture.symlink_to(outside)

    report = verify_harness(initialized_project)

    assert _drift_warnings(report) == []


def test_cli_check_and_status_show_drift_warnings_without_exposing_content(
    initialized_project: Path,
) -> None:
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["additional_private_setting"] = "SECRET_CONFIG_VALUE"
    old_sdd = "# sdd version antigua\n"
    (initialized_project / "AGENTS.md").write_text(
        "# SECRET_LOCAL_CONTENT_VALUE\n", encoding="utf-8"
    )
    (initialized_project / ".compass/skills/sdd-workflow/SKILL.md").write_text(
        old_sdd, encoding="utf-8"
    )
    (initialized_project / ".compass/skills/ui-design/SKILL.md").write_text(
        "# ui local SECRET_LOCAL_CONTENT_VALUE\n", encoding="utf-8"
    )
    hashes = data["managed_file_hashes"]
    hashes["AGENTS.md"] = _sha256_text("# version instalada\n")
    hashes[".compass/skills/sdd-workflow/SKILL.md"] = _sha256_text(old_sdd)
    hashes.pop(".compass/skills/ui-design/SKILL.md", None)
    _write_json_file(config_path, data)

    runner = CliRunner()
    for command in ("check", "status"):
        result = runner.invoke(app, [command, "--path", str(initialized_project)])
        assert result.exit_code == 0
        output = result.output
        for code, path in (
            ("TEMPLATE_OUTDATED", ".compass/skills/sdd-workflow/SKILL.md"),
            ("TEMPLATE_CUSTOMIZED", "AGENTS.md"),
            ("TEMPLATE_TRACKING_MISSING", ".compass/skills/ui-design/SKILL.md"),
        ):
            assert f"[{code}]" in output
            assert path in output
        assert "compass update" in output.lower()
        assert "conserva" in output.lower() or "conservar" in output.lower()
        assert "compass update --preview" in output.lower()
        assert "SECRET_LOCAL_CONTENT_VALUE" not in output
        assert "SECRET_CONFIG_VALUE" not in output


def test_cli_check_keeps_failure_and_still_shows_drift_warnings(
    initialized_project: Path,
) -> None:
    (initialized_project / "AGENTS.md").write_text("# Local\n", encoding="utf-8")
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["managed_file_hashes"].pop("AGENTS.md", None)
    _write_json_file(config_path, data)
    handoff_file = initialized_project / "docs/brain/handoff.md"
    handoff_file.write_text("\n".join(f"line {i}" for i in range(35)) + "\n", encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(app, ["check", "--path", str(initialized_project)])

    assert result.exit_code == 1
    assert "=== COMPASS_CHECK_FAILED ===" in result.output
    assert "[BUDGET_EXCEEDED]" in result.output
    assert "[TEMPLATE_TRACKING_MISSING]" in result.output
    assert "AGENTS.md" in result.output


def test_cli_status_shows_preparation_warnings_without_exposing_values(
    initialized_project: Path,
) -> None:
    config_path = initialized_project / ".compass" / "config.json"
    data = _read_json_file(config_path)
    data["test_command"] = "SECRET_STATUS_COMMAND_VALUE"
    _write_json_file(config_path, data)

    runner = CliRunner()
    result = runner.invoke(app, ["status", "--path", str(initialized_project)])

    assert result.exit_code == 0
    assert "=== COMPASS_STATUS ===" in result.output
    assert "[COMMAND_DRIFT]" in result.output
    assert "docs/brain/architecture.md" in result.output
    assert "SECRET_STATUS_COMMAND_VALUE" not in result.output


def test_verify_harness_parses_markdown_heading_tasks_and_mixed_formats(
    initialized_project: Path,
) -> None:
    """Reconoce tareas en encabezados Markdown (#..######), asteriscos y formatos mezclados."""
    spec_dir = initialized_project / "specs" / "02-headings"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (spec_dir / "plan.md").write_text("# Plan\n", encoding="utf-8")

    tasks_content = (
        "# Tasks\n\n"
        "### [x] **Tarea 1: Encabezado con prueba**\n"
        "- **Prueba Observada**:\n"
        "  Salida: 2 passed in 0.05s\n\n"
        "## [ ] **Tarea 2: Encabezado abierto**\n"
        "- **Prueba Observada**: *(Pendiente)*\n\n"
        "* [x] **Tarea 3: Lista con asterisco y prueba**\n"
        "  - **Prueba Observada**: Salida: ok\n\n"
        "- [x] **Tarea 4: Lista con guion y prueba**\n"
        "  - **Prueba Observada**: Salida: ok\n"
    )
    (spec_dir / "tasks.md").write_text(tasks_content, encoding="utf-8")

    report = verify_harness(initialized_project)
    assert report.passed is True
    assert report.issues == ()
    assert len(report.specs_progress) == 1
    progress = report.specs_progress[0]
    assert progress.total_tasks == 4
    assert progress.completed_tasks == 3
    assert progress.tasks_missing_proof == ()

    runner = CliRunner()
    status_res = runner.invoke(app, ["status", "--path", str(initialized_project)])
    assert status_res.exit_code == 0
    assert "02-headings: 3/4 tareas completadas" in status_res.output

    check_res = runner.invoke(app, ["check", "--path", str(initialized_project)])
    assert check_res.exit_code == 0
    assert "3 completadas validas" in check_res.output


def test_verify_harness_detects_missing_or_empty_proof_in_heading_tasks(
    initialized_project: Path,
) -> None:
    """Reporta MISSING_OBSERVED_PROOF en encabezados [x] con prueba vacia o pendiente."""
    spec_dir = initialized_project / "specs" / "03-heading-gaps"
    spec_dir.mkdir(parents=True)
    (spec_dir / "tasks.md").write_text(
        "# Tasks\n\n"
        "### [x] **Tarea 1: Encabezado sin seccion de prueba**\n"
        "- Detalle cualquiera\n\n"
        "### [X] **Tarea 2: Encabezado con prueba vacia**\n"
        "- **Prueba Observada**:\n\n"
        "#### [x] **Tarea 3: Encabezado con pending**\n"
        "- **Prueba Observada**: (pending)\n",
        encoding="utf-8",
    )

    report = verify_harness(initialized_project)
    assert report.passed is False
    assert len(report.specs_progress) == 1
    progress = report.specs_progress[0]
    assert progress.total_tasks == 3
    assert progress.completed_tasks == 3
    assert len(progress.tasks_missing_proof) == 3

    proof_issues = [i for i in report.issues if i.code == "MISSING_OBSERVED_PROOF"]
    assert len(proof_issues) == 3

    runner = CliRunner()
    check_res = runner.invoke(app, ["check", "--path", str(initialized_project)])
    assert check_res.exit_code == 1
    assert "[MISSING_OBSERVED_PROOF]" in check_res.output


def test_verify_harness_isolates_task_body_from_following_task_proof(
    initialized_project: Path,
) -> None:
    """La prueba observada de una tarea siguiente (lista o encabezado) no satisface la anterior."""
    spec_dir = initialized_project / "specs" / "04-isolation"
    spec_dir.mkdir(parents=True)
    (spec_dir / "tasks.md").write_text(
        "# Tasks\n\n"
        "- [x] **Tarea 1: Lista sin prueba seguida de encabezado con prueba**\n"
        "  - Sin prueba propia.\n\n"
        "### [x] **Tarea 2: Encabezado con prueba real**\n"
        "- **Prueba Observada**:\n"
        "  Salida: 1 passed in 0.01s\n\n"
        "### [x] **Tarea 3: Encabezado sin prueba seguido de lista con prueba**\n"
        "- Sin prueba propia.\n\n"
        "- [x] **Tarea 4: Lista con prueba real**\n"
        "  - **Prueba Observada**:\n"
        "    Salida: 1 passed in 0.01s\n",
        encoding="utf-8",
    )

    report = verify_harness(initialized_project)
    assert report.passed is False
    progress = report.specs_progress[0]
    assert progress.total_tasks == 4
    assert progress.completed_tasks == 4
    assert len(progress.tasks_missing_proof) == 2
    assert "Tarea 1" in progress.tasks_missing_proof[0]
    assert "Tarea 3" in progress.tasks_missing_proof[1]


def test_verify_harness_ignores_fenced_code_blocks_in_tasks_md(
    initialized_project: Path,
) -> None:
    """Ignora checkboxes y cabeceras Prueba Observada dentro de bloques ``` y ~~~."""
    spec_dir = initialized_project / "specs" / "05-fences"
    spec_dir.mkdir(parents=True)
    (spec_dir / "tasks.md").write_text(
        "# Tasks\n\n"
        "Ejemplo de plantilla:\n"
        "```markdown\n"
        "- [x] **Tarea falsa en backticks**\n"
        "  - **Prueba Observada**: Salida falsa\n"
        "1. [x] **Marcador no estandar dentro de fence**\n"
        "```\n\n"
        "~~~markdown\n"
        "### [x] **Tarea falsa en tildes**\n"
        "- **Prueba Observada**: Salida falsa\n"
        "~~~\n\n"
        "- [x] **Tarea real sin prueba propia**\n"
        "  ```markdown\n"
        "  - **Prueba Observada**: Falsa dentro de codigo\n"
        "  ```\n\n"
        "- [x] **Tarea real con bloque vacio tras header**\n"
        "  - **Prueba Observada**:\n"
        "    ```bash\n"
        "    ```\n\n"
        "- [x] **Tarea real valida con bloque de salida**\n"
        "  - **Prueba Observada**:\n"
        "    ```bash\n"
        "    pytest -q\n"
        "    1 passed in 0.02s\n"
        "    ```\n",
        encoding="utf-8",
    )

    report = verify_harness(initialized_project)
    assert report.passed is False
    progress = report.specs_progress[0]
    assert progress.total_tasks == 3
    assert progress.completed_tasks == 3
    assert len(progress.tasks_missing_proof) == 2
    assert "Tarea real sin prueba propia" in progress.tasks_missing_proof[0]
    assert "Tarea real con bloque vacio tras header" in progress.tasks_missing_proof[1]

    unparsed_issues = [i for i in report.issues if i.code == "UNPARSED_TASK_MARKER"]
    assert unparsed_issues == []


def test_verify_harness_reports_unparsed_closed_task_markers_with_line_and_example(
    initialized_project: Path,
) -> None:
    """Emite UNPARSED_TASK_MARKER con ruta, linea 1-based y ejemplo ante cierres no soportados."""
    spec_dir = initialized_project / "specs" / "06-unparsed"
    spec_dir.mkdir(parents=True)
    (spec_dir / "tasks.md").write_text(
        "# Tasks\n\n"
        "1. [x] Demo numerada\n"
        "2) [X] Demo parentesis\n"
        "+ [x] Demo con mas\n"
        "####### [x] Demo nivel 7\n"
        "[x] Demo sin marcador\n",
        encoding="utf-8",
    )

    report = verify_harness(initialized_project)
    assert report.passed is False
    unparsed = [i for i in report.issues if i.code == "UNPARSED_TASK_MARKER"]
    assert len(unparsed) == 5

    expected_lines = [3, 4, 5, 6, 7]
    for issue, line_no in zip(unparsed, expected_lines, strict=True):
        assert issue.path == "specs/06-unparsed/tasks.md"
        assert f"Linea {line_no}" in issue.message or f"linea {line_no}" in issue.message.lower()
        assert "- [x]" in issue.message
        assert "### [x]" in issue.message

    runner = CliRunner()
    check_res = runner.invoke(app, ["check", "--path", str(initialized_project)])
    assert check_res.exit_code == 1
    assert "[UNPARSED_TASK_MARKER] specs/06-unparsed/tasks.md:" in check_res.output




