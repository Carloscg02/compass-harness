"""Tests para el motor de sincronizacion y actualizacion (updater) de compass-harness."""

import json
from pathlib import Path
import pytest

from compass_harness.core.installer import apply_installation
from compass_harness.core.renderer import ProjectConfig
from compass_harness.core.updater import (
    UpdatePlan,
    UpdateResult,
    apply_update,
    extract_project_config,
    plan_update,
    save_project_config,
)
from typer.testing import CliRunner
from compass_harness.cli import app


@pytest.fixture
def existing_project_without_config_json(tmp_path: Path) -> Path:
    """Crea un proyecto inicializado con Compass pero sin archivo .compass/config.json."""
    config = ProjectConfig(
        project_name="legacy-project",
        project_goal="Sistema de pagos legacy",
        tech_stack="python, fast-api",
        domain="Fintech & Payments",
        architecture_style="hexagonal",
        model_strategy="subagent-fast",
        target_assistants=("antigravity", "claude"),
        test_command="pytest -v",
        lint_command="ruff check .",
        e2e_command="playwright test",
    )
    apply_installation(tmp_path, config)
    # Retiramos explicitamente config.json para simular el proyecto antiguo sin huellas
    config_file = tmp_path / ".compass" / "config.json"
    if config_file.exists():
        config_file.unlink()
    assert not config_file.exists()
    return tmp_path


def test_extract_project_config_from_existing_brain(
    existing_project_without_config_json: Path,
) -> None:
    """Debe reconstruir la configuracion inspeccionando docs/brain y symlinks."""
    config = extract_project_config(existing_project_without_config_json)

    assert isinstance(config, ProjectConfig)
    assert config.project_name == "legacy-project"
    assert config.project_goal == "Sistema de pagos legacy"
    assert "python" in config.tech_stack
    assert config.domain == "Fintech & Payments"
    assert config.architecture_style == "hexagonal"
    assert config.model_strategy == "subagent-fast"
    assert "antigravity" in config.target_assistants
    assert "claude" in config.target_assistants
    assert config.test_command == "pytest -v"
    assert config.lint_command == "ruff check ."
    assert config.e2e_command == "playwright test"


def test_extract_project_config_from_config_json(tmp_path: Path) -> None:
    """Si existe .compass/config.json, debe leerlo directamente."""
    compass_dir = tmp_path / ".compass"
    compass_dir.mkdir(parents=True, exist_ok=True)
    config_file = compass_dir / "config.json"
    data = {
        "project_name": "json-project",
        "project_goal": "Proyecto configurado con JSON",
        "tech_stack": "typescript, react",
        "domain": "E-commerce",
        "architecture_style": "layered",
        "model_strategy": "single",
        "target_assistants": ["antigravity", "cursor"],
        "test_command": "npm test",
        "lint_command": "npm run lint",
        "e2e_command": "npm run e2e",
    }
    config_file.write_text(json.dumps(data), encoding="utf-8")

    # Requiere AGENTS.md y docs/brain/index.md para confirmar que esta inicializado
    (tmp_path / "AGENTS.md").write_text("# Agents", encoding="utf-8")
    (tmp_path / "docs" / "brain").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "brain" / "index.md").write_text("# Cerebro", encoding="utf-8")

    config = extract_project_config(tmp_path)

    assert config.project_name == "json-project"
    assert config.project_goal == "Proyecto configurado con JSON"
    assert config.tech_stack == "typescript, react"
    assert config.domain == "E-commerce"
    assert config.architecture_style == "layered"
    assert config.model_strategy == "single"
    assert config.target_assistants == ("antigravity", "cursor")
    assert config.test_command == "npm test"
    assert config.lint_command == "npm run lint"
    assert config.e2e_command == "npm run e2e"


def test_extract_project_config_uninitialized_raises(tmp_path: Path) -> None:
    """Un directorio sin inicializar debe lanzar FileNotFoundError."""
    with pytest.raises(FileNotFoundError) as exc_info:
        extract_project_config(tmp_path)
    assert "no esta inicializado" in str(exc_info.value).lower()


def test_save_project_config(tmp_path: Path) -> None:
    """save_project_config debe persistir la configuracion en .compass/config.json."""
    config = ProjectConfig(
        project_name="saved-project",
        project_goal="Probar guardado",
        tech_stack="python",
        domain="Core",
        target_assistants=("antigravity",),
    )
    saved_path = save_project_config(tmp_path, config)

    assert saved_path == tmp_path / ".compass" / "config.json"
    assert saved_path.is_file()

    content = json.loads(saved_path.read_text(encoding="utf-8"))
    assert content["project_name"] == "saved-project"
    assert content["target_assistants"] == ["antigravity"]


def test_plan_update_identifies_stateless_and_preserves_stateful(
    existing_project_without_config_json: Path,
) -> None:
    """plan_update debe marcar skills y AGENTS para actualizar y preservar modulos y handoff."""
    root = existing_project_without_config_json

    # Crear memoria viva personalizada en el proyecto
    custom_module = root / "docs" / "brain" / "modules" / "billing.md"
    custom_module.write_text("# Modulo Billing\nLogica viva.", encoding="utf-8")

    custom_decision = root / "docs" / "brain" / "decisions" / "0002-custom.md"
    custom_decision.write_text("# ADR 0002\nPersonalizado.", encoding="utf-8")

    custom_handoff = root / "docs" / "brain" / "handoff.md"
    custom_handoff.write_text("# Handoff vivo\nNo sobreescribir.", encoding="utf-8")

    config = extract_project_config(root)
    old_agents = "# Old AGENTS router obsolete\n"
    old_tdd = "# Old TDD skill version 0.1\n"
    old_sdd = "# Old SDD skill version 0.1\n"
    (root / "AGENTS.md").write_text(old_agents, encoding="utf-8")
    (root / "CLAUDE.md").write_text("# Old Claude bridge\n", encoding="utf-8")
    (root / ".compass/skills/tdd/SKILL.md").write_text(old_tdd, encoding="utf-8")
    (root / ".compass/skills/sdd-workflow/SKILL.md").write_text(old_sdd, encoding="utf-8")
    save_project_config(
        root,
        config,
        managed_file_hashes={
            "AGENTS.md": _sha256_text(old_agents),
            ".compass/skills/tdd/SKILL.md": _sha256_text(old_tdd),
            ".compass/skills/sdd-workflow/SKILL.md": _sha256_text(old_sdd),
        },
    )
    broken_link = root / ".agents/skills/tdd"
    broken_link.unlink()

    plan = plan_update(root, config)

    assert isinstance(plan, UpdatePlan)
    # Archivos a actualizar: stateless obsoletos (skills, AGENTS.md, CLAUDE.md)
    assert "AGENTS.md" in plan.files_to_update
    assert "CLAUDE.md" in plan.files_to_update
    assert ".compass/skills/tdd/SKILL.md" in plan.files_to_update
    assert ".compass/skills/sdd-workflow/SKILL.md" in plan.files_to_update

    # Inmutabilidad de archivos de memoria viva
    assert "docs/brain/modules/billing.md" in plan.preserved_files
    assert "docs/brain/decisions/0002-custom.md" in plan.preserved_files
    assert "docs/brain/handoff.md" in plan.preserved_files
    assert "docs/brain/index.md" in plan.preserved_files
    assert "docs/brain/architecture.md" in plan.preserved_files

    # Ningun archivo protegido debe figurar en files_to_update
    for protected in plan.preserved_files:
        assert protected not in plan.files_to_update

    # Solo el enlace roto se planifica; los correctos no se recrean
    symlink_links = {s.link_path for s in plan.symlinks_to_repair}
    assert ".agents/skills/tdd" in symlink_links
    assert ".claude/skills/tdd" not in symlink_links


def test_apply_update_updates_skills_and_agents_and_preserves_living_memory(
    existing_project_without_config_json: Path,
) -> None:
    """apply_update actualiza skills y AGENTS.md pero no toca ningun archivo de memoria viva."""
    root = existing_project_without_config_json
    config = extract_project_config(root)

    # Modificar skills y AGENTS para simular versiones obsoletas acreditadas
    old_agents = "# Old AGENTS router obsolete\n"
    old_tdd = "# Old TDD skill version 0.1\n"
    agents_file = root / "AGENTS.md"
    agents_file.write_text(old_agents, encoding="utf-8")

    tdd_skill_file = root / ".compass" / "skills" / "tdd" / "SKILL.md"
    tdd_skill_file.write_text(old_tdd, encoding="utf-8")
    save_project_config(
        root,
        config,
        managed_file_hashes={
            "AGENTS.md": _sha256_text(old_agents),
            ".compass/skills/tdd/SKILL.md": _sha256_text(old_tdd),
        },
    )

    # Modificar o añadir fichas de memoria viva
    custom_module = root / "docs" / "brain" / "modules" / "billing.md"
    custom_module.write_text("# Modulo Billing Vivo\nLogica intacta.", encoding="utf-8")

    custom_decision = root / "docs" / "brain" / "decisions" / "0003-billing-db.md"
    custom_decision.write_text("# ADR 0003: Postgres para billing\nIntacto.", encoding="utf-8")

    handoff_file = root / "docs" / "brain" / "handoff.md"
    handoff_content = "# Handoff Vivo\nTurno 15 en progreso.\n"
    handoff_file.write_text(handoff_content, encoding="utf-8")

    result = apply_update(root, config)

    assert isinstance(result, UpdateResult)
    assert result.config_saved is True
    assert (root / ".compass" / "config.json").is_file()

    # Archivos actualizados efectivamente
    assert "AGENTS.md" in result.updated_files
    assert ".compass/skills/tdd/SKILL.md" in result.updated_files
    assert "# Old AGENTS router obsolete" not in agents_file.read_text(encoding="utf-8")
    assert "# Old TDD skill version 0.1" not in tdd_skill_file.read_text(encoding="utf-8")

    # Inmutabilidad estricta de la memoria viva
    assert custom_module.read_text(encoding="utf-8") == "# Modulo Billing Vivo\nLogica intacta."
    assert custom_decision.read_text(encoding="utf-8") == "# ADR 0003: Postgres para billing\nIntacto."
    assert handoff_file.read_text(encoding="utf-8") == handoff_content

    # Ningun archivo de memoria viva figura en updated_files
    for updated in result.updated_files:
        assert not updated.startswith("docs/brain/modules/")
        assert not updated.startswith("docs/brain/decisions/")
        assert updated != "docs/brain/handoff.md"
        assert updated != "docs/brain/index.md"
        assert updated != "docs/brain/architecture.md"

    # Los archivos de memoria viva figuran en preserved_files
    assert "docs/brain/modules/billing.md" in result.preserved_files
    assert "docs/brain/decisions/0003-billing-db.md" in result.preserved_files
    assert "docs/brain/handoff.md" in result.preserved_files


def test_apply_update_idempotency_and_force(
    existing_project_without_config_json: Path,
) -> None:
    """Una segunda ejecucion consecutiva de apply_update omite archivos identicos salvo con --force."""
    root = existing_project_without_config_json
    config = extract_project_config(root)

    # Primera ejecucion (actualiza lo que difiera)
    res1 = apply_update(root, config)
    assert isinstance(res1, UpdateResult)

    # Segunda ejecucion inmediata sin force: debe omitir los archivos ya actualizados
    res2 = apply_update(root, config, force=False)
    assert len(res2.updated_files) == 0
    assert len(res2.skipped_files) > 0
    assert "AGENTS.md" in res2.skipped_files
    assert ".compass/skills/tdd/SKILL.md" in res2.skipped_files

    # Tercera ejecucion con force=True: sobreescribe todos los stateless
    res3 = apply_update(root, config, force=True)
    assert len(res3.updated_files) > 0
    assert len(res3.skipped_files) == 0
    assert "AGENTS.md" in res3.updated_files


def test_apply_update_repairs_broken_symlinks(
    existing_project_without_config_json: Path,
) -> None:
    """apply_update repara enlaces simbolicos rotos o eliminados."""
    root = existing_project_without_config_json
    symlink_path = root / ".agents" / "skills" / "tdd"

    # Romper el symlink eliminandolo
    if symlink_path.is_symlink():
        symlink_path.unlink()

    assert not symlink_path.exists()

    config = extract_project_config(root)
    result = apply_update(root, config)

    assert symlink_path.is_symlink()
    assert symlink_path.resolve().exists()
    assert ".agents/skills/tdd" in result.repaired_symlinks


def test_cli_update_not_initialized(tmp_path: Path) -> None:
    """compass update sobre carpeta sin inicializar falla con COMPASS_NOT_INITIALIZED."""
    runner = CliRunner()
    result = runner.invoke(app, ["update", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "=== COMPASS_NOT_INITIALIZED ===" in result.stdout
    assert "no esta" in result.stdout.lower()
    assert "inicializado" in result.stdout.lower()


def test_cli_update_both_preview_and_apply(
    existing_project_without_config_json: Path,
) -> None:
    """compass update con --preview y --apply simultaneos falla."""
    runner = CliRunner()
    result = runner.invoke(
        app,
        ["update", "--path", str(existing_project_without_config_json), "--preview", "--apply"],
    )

    assert result.exit_code == 1
    assert "No se pueden especificar --preview y --apply simultaneamente" in result.stdout


def test_cli_update_required_info_screen(
    existing_project_without_config_json: Path,
) -> None:
    """compass update sin flags emite COMPASS_UPDATE_REQUIRED con estado y opciones."""
    runner = CliRunner()
    result = runner.invoke(app, ["update", "--path", str(existing_project_without_config_json)])

    assert result.exit_code == 0
    assert "=== COMPASS_UPDATE_REQUIRED ===" in result.stdout
    assert "--preview" in result.stdout
    assert "--apply" in result.stdout
    assert "legacy-project" in result.stdout


def test_cli_update_preview(
    existing_project_without_config_json: Path,
) -> None:
    """compass update --preview muestra el plan sin modificar disco."""
    root = existing_project_without_config_json
    (root / "CLAUDE.md").write_text("# Old Claude bridge\n", encoding="utf-8")
    broken_link = root / ".agents" / "skills" / "tdd"
    broken_link.unlink()
    runner = CliRunner()
    result = runner.invoke(app, ["update", "--path", str(root), "--preview"])

    assert result.exit_code == 0
    assert "=== COMPASS_UPDATE_PLAN ===" in result.stdout
    assert "[UPDATE] CLAUDE.md" in result.stdout
    assert "[PRESERVED]" in result.stdout
    assert "[SYMLINK] .agents/skills/tdd" in result.stdout
    assert "AGENTS.md" in result.stdout
    assert not broken_link.exists()
    # El archivo config.json no se crea en modo preview
    assert not (root / ".compass" / "config.json").exists()


def test_cli_update_apply_and_health_summary(
    existing_project_without_config_json: Path,
) -> None:
    """compass update --apply actualiza y muestra el resumen de salud post-update."""
    root = existing_project_without_config_json
    config = extract_project_config(root)
    old_agents = "# Obsolete AGENTS router\n"
    (root / "AGENTS.md").write_text(old_agents, encoding="utf-8")
    save_project_config(
        root,
        config,
        managed_file_hashes={"AGENTS.md": _sha256_text(old_agents)},
    )

    runner = CliRunner()
    result = runner.invoke(app, ["update", "--path", str(root), "--apply"])

    assert result.exit_code == 0
    assert "=== COMPASS_UPDATE_APPLIED ===" in result.stdout
    assert "[UPDATED] AGENTS.md" in result.stdout
    assert "[SYMLINK]" not in result.stdout
    assert "Resumen de salud del arnes" in result.stdout
    assert "HEALTHY" in result.stdout
    assert (root / ".compass" / "config.json").is_file()


def test_cli_update_apply_force(
    existing_project_without_config_json: Path,
) -> None:
    """compass update --apply --force sobreescribe incluso si los archivos no cambiaron."""
    root = existing_project_without_config_json
    runner = CliRunner()

    # Primera aplicacion
    runner.invoke(app, ["update", "--path", str(root), "--apply"])

    # Segunda aplicacion con force
    result_force = runner.invoke(app, ["update", "--path", str(root), "--apply", "--force"])
    assert result_force.exit_code == 0
    assert "=== COMPASS_UPDATE_APPLIED ===" in result_force.stdout
    assert "[UPDATED] AGENTS.md" in result_force.stdout


def _sha256_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_config_json(root: Path) -> dict:
    return json.loads((root / ".compass" / "config.json").read_text(encoding="utf-8"))


def _write_config_json(root: Path, data: dict) -> None:
    (root / ".compass" / "config.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _snapshot_tree(root: Path) -> dict[str, tuple[str, bytes | str]]:
    import os

    snapshot: dict[str, tuple[str, bytes | str]] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            snapshot[rel] = ("link", os.readlink(path))
        elif path.is_file():
            snapshot[rel] = ("file", path.read_bytes())
    return snapshot


def _build_mixed_update_project(tmp_path: Path):
    from compass_harness.core.renderer import render_project_bundle

    config = ProjectConfig(
        project_name="mixed-demo",
        project_goal="Probar actualizacion segura",
        tech_stack="python",
        domain="Operaciones",
        architecture_style="layered",
        target_assistants=("antigravity", "claude"),
        test_command="pytest -q",
        lint_command="ruff check .",
        e2e_command="N/A",
    )
    apply_installation(tmp_path, config)
    bundle = render_project_bundle(config)
    data = _load_config_json(tmp_path)

    outdated_agents = "# AGENTS version anterior\n"
    (tmp_path / "AGENTS.md").write_text(outdated_agents, encoding="utf-8")
    data["managed_file_hashes"]["AGENTS.md"] = _sha256_text(outdated_agents)

    identical_tdd = ".compass/skills/tdd/SKILL.md"
    data["managed_file_hashes"][identical_tdd] = "b" * 64

    customized_sdd = ".compass/skills/sdd-workflow/SKILL.md"
    sdd_hash = data["managed_file_hashes"][customized_sdd]
    sdd_custom = "# sdd personalizado local\n"
    (tmp_path / customized_sdd).write_text(sdd_custom, encoding="utf-8")

    divergent_ui = ".compass/skills/ui-design/SKILL.md"
    data["managed_file_hashes"].pop(divergent_ui, None)
    ui_custom = "# ui divergente sin huella\n"
    (tmp_path / divergent_ui).write_text(ui_custom, encoding="utf-8")

    _write_config_json(tmp_path, data)
    return config, bundle, {
        "outdated_agents": outdated_agents,
        "identical_tdd": identical_tdd,
        "customized_sdd": customized_sdd,
        "sdd_hash": sdd_hash,
        "sdd_custom": sdd_custom,
        "divergent_ui": divergent_ui,
        "ui_custom": ui_custom,
    }


def test_update_preview_anticipates_writes_conflicts_and_omissions_without_mutating(
    tmp_path: Path,
) -> None:
    _config, _bundle, state = _build_mixed_update_project(tmp_path)
    before = _snapshot_tree(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["update", "--path", str(tmp_path), "--preview"])

    assert result.exit_code == 0
    output = result.output
    assert "=== COMPASS_UPDATE_PLAN ===" in output
    assert "[UPDATE] AGENTS.md" in output
    assert "[CONFLICT]" in output
    assert state["customized_sdd"] in output
    assert state["divergent_ui"] in output
    assert state["identical_tdd"] in output
    assert "--force" in output and "forz" in output.lower()
    assert _snapshot_tree(tmp_path) == before


def test_apply_update_updates_outdated_adopts_identical_and_preserves_conflicts(
    tmp_path: Path,
) -> None:
    from compass_harness.core.verifier import verify_harness

    config, bundle, state = _build_mixed_update_project(tmp_path)
    design = tmp_path / "docs" / "brain" / "design.md"
    original_design = b"## Design Tokens\nArcilla\n## Typography\nSerif\n"
    design.write_bytes(original_design)
    extra = _load_config_json(tmp_path)
    extra["custom_metadata"] = "conservar"
    _write_config_json(tmp_path, extra)

    result = apply_update(tmp_path, config)

    assert "AGENTS.md" in result.updated_files
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == bundle["AGENTS.md"]
    assert state["identical_tdd"] in result.skipped_files
    assert state["identical_tdd"] in result.adopted_files
    assert state["identical_tdd"] not in result.updated_files
    assert state["customized_sdd"] in result.preserved_conflicts
    assert state["divergent_ui"] in result.preserved_conflicts
    assert state["customized_sdd"] not in result.updated_files
    assert state["divergent_ui"] not in result.updated_files
    assert (tmp_path / state["customized_sdd"]).read_text(encoding="utf-8") == state["sdd_custom"]
    assert (tmp_path / state["divergent_ui"]).read_text(encoding="utf-8") == state["ui_custom"]
    assert result.config_saved is True
    assert design.read_bytes() == original_design

    data = _load_config_json(tmp_path)
    hashes = data["managed_file_hashes"]
    assert data["custom_metadata"] == "conservar"
    assert hashes["AGENTS.md"] == _sha256_text(bundle["AGENTS.md"])
    assert hashes[state["identical_tdd"]] == _sha256_text(bundle[state["identical_tdd"]])
    assert hashes[state["customized_sdd"]] == state["sdd_hash"]
    assert state["divergent_ui"] not in hashes

    report = verify_harness(tmp_path)
    assert report.passed is True
    drift_codes = {
        (warning.code, warning.path)
        for warning in report.warnings
        if warning.code.startswith("TEMPLATE_")
    }
    assert drift_codes == {
        ("TEMPLATE_CUSTOMIZED", state["customized_sdd"]),
        ("TEMPLATE_TRACKING_MISSING", state["divergent_ui"]),
    }


def test_apply_update_force_replaces_conflicts_and_records_new_render(tmp_path: Path) -> None:
    from compass_harness.core.verifier import verify_harness

    config, bundle, state = _build_mixed_update_project(tmp_path)
    design = tmp_path / "docs" / "brain" / "design.md"
    original_design = b"## Design Tokens\nArcilla\n## Typography\nSerif\n"
    design.write_bytes(original_design)

    result = apply_update(tmp_path, config, force=True)

    for rel in (
        "AGENTS.md",
        state["customized_sdd"],
        state["divergent_ui"],
        state["identical_tdd"],
    ):
        assert rel in result.updated_files
    assert (tmp_path / state["customized_sdd"]).read_text(encoding="utf-8") == bundle[state["customized_sdd"]]
    assert (tmp_path / state["divergent_ui"]).read_text(encoding="utf-8") == bundle[state["divergent_ui"]]
    assert result.preserved_conflicts == ()
    assert design.read_bytes() == original_design

    hashes = _load_config_json(tmp_path)["managed_file_hashes"]
    for rel in (
        "AGENTS.md",
        ".compass/skills/tdd/SKILL.md",
        ".compass/skills/project-architect/SKILL.md",
        state["customized_sdd"],
        ".compass/skills/mentor-guide/SKILL.md",
        state["divergent_ui"],
    ):
        assert hashes[rel] == _sha256_text(bundle[rel])
    report = verify_harness(tmp_path)
    assert report.passed is True
    assert [w for w in report.warnings if w.code.startswith("TEMPLATE_")] == []


def test_isolated_edit_is_preserved_until_force(tmp_path: Path) -> None:
    from compass_harness.core.verifier import verify_harness

    config = ProjectConfig(
        project_name="isin-demo",
        project_goal="Conservar edicion aislada",
        tech_stack="python",
        target_assistants=("antigravity",),
    )
    apply_installation(tmp_path, config)
    rel = ".compass/skills/ui-design/SKILL.md"
    custom = "# Edicion propia aislada\n"
    (tmp_path / rel).write_text(custom, encoding="utf-8")
    hashes_before = _load_config_json(tmp_path)["managed_file_hashes"]

    result = apply_update(tmp_path, config)

    assert rel in result.preserved_conflicts
    assert rel not in result.updated_files
    assert (tmp_path / rel).read_text(encoding="utf-8") == custom
    assert _load_config_json(tmp_path)["managed_file_hashes"] == hashes_before
    assert result.config_saved is False
    report = verify_harness(tmp_path)
    assert [(w.code, w.path) for w in report.warnings if w.path == rel] == [
        ("TEMPLATE_CUSTOMIZED", rel)
    ]

    forced = apply_update(tmp_path, config, force=True)
    assert rel in forced.updated_files
    assert (tmp_path / rel).read_text(encoding="utf-8") != custom


def test_second_normal_update_writes_nothing_recreates_no_links_and_keeps_live_memory(
    tmp_path: Path,
) -> None:
    import os

    config = ProjectConfig(
        project_name="idempotent-demo",
        project_goal="No escribir de mas",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )
    apply_installation(tmp_path, config)
    # Primer update normal desde proyecto sin configuracion: adopta identicos y guarda metadatos
    (tmp_path / ".compass" / "config.json").unlink()
    live_files = {
        "docs/brain/handoff.md": "# Handoff vivo\nMemoria protegida.\n",
        "docs/brain/modules/live.md": "# Modulo vivo\n",
        "docs/brain/decisions/0002-live.md": "# ADR vivo\n",
        "docs/brain/design.md": "## Design Tokens\nArcilla\n## Typography\nSerif\n",
        "specs/01-demo/tasks.md": "# Tasks locales\n",
        "guides/local-GUIDE.md": "# Guia local\n",
        "docs/brain/operations/index.md": "# Operaciones\n- [local](local.md)\n",
    }
    for rel, content in live_files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    first = apply_update(tmp_path, config)
    assert first.config_saved is True
    assert first.repaired_symlinks == ()

    memory_before = {rel: (tmp_path / rel).read_bytes() for rel in live_files}
    tree_before = _snapshot_tree(tmp_path)
    symlinks = [
        p
        for p in tmp_path.rglob("*")
        if p.is_symlink()
    ]
    symlink_stats_before = {
        p.relative_to(tmp_path).as_posix(): (os.readlink(p), p.lstat().st_ino, p.lstat().st_mtime_ns)
        for p in symlinks
    }
    config_bytes_before = (tmp_path / ".compass" / "config.json").read_bytes()

    second = apply_update(tmp_path, config)

    assert second.updated_files == ()
    assert second.skipped_files
    assert second.repaired_symlinks == ()
    assert second.adopted_files == ()
    assert second.config_saved is False
    assert _snapshot_tree(tmp_path) == tree_before
    assert (tmp_path / ".compass" / "config.json").read_bytes() == config_bytes_before
    symlink_stats_after = {
        p.relative_to(tmp_path).as_posix(): (os.readlink(p), p.lstat().st_ino, p.lstat().st_mtime_ns)
        for p in symlinks
    }
    assert symlink_stats_after == symlink_stats_before
    assert {rel: (tmp_path / rel).read_bytes() for rel in live_files} == memory_before

    runner = CliRunner()
    cli_second = runner.invoke(app, ["update", "--path", str(tmp_path), "--apply"])
    assert cli_second.exit_code == 0
    assert "[UPDATED]" not in cli_second.output
    assert "[SYMLINK]" not in cli_second.output
    assert "[ADOPT]" not in cli_second.output
    assert "Configuracion sin cambios" in cli_second.output
    assert _snapshot_tree(tmp_path) == tree_before

    forced = apply_update(tmp_path, config, force=True)
    assert forced.repaired_symlinks == ()
    assert {rel: (tmp_path / rel).read_bytes() for rel in live_files} == memory_before
    assert all(rel not in forced.updated_files for rel in live_files)
    # Los enlaces correctos siguen siendo los mismos objetos
    symlink_stats_forced = {
        p.relative_to(tmp_path).as_posix(): (os.readlink(p), p.lstat().st_ino, p.lstat().st_mtime_ns)
        for p in symlinks
    }
    assert symlink_stats_forced == symlink_stats_before


def test_plan_and_apply_update_never_overwrite_external_managed_symlink_even_with_force(
    tmp_path: Path,
) -> None:
    config = ProjectConfig(
        project_name="symlink-managed",
        project_goal="No escapar por symlink",
        tech_stack="python",
        target_assistants=("antigravity",),
    )
    apply_installation(tmp_path, config)
    outside = tmp_path.parent / f"{tmp_path.name}-outside-skill.md"
    outside.write_text("# OUTSIDE_ORIGINAL\n", encoding="utf-8")
    rel = ".compass/skills/tdd/SKILL.md"
    link = tmp_path / rel
    link.unlink()
    link.symlink_to(outside)

    for force in (False, True):
        plan = plan_update(tmp_path, config, force=force)
        assert rel in plan.preserved_conflicts
        assert rel not in plan.files_to_update
        result = apply_update(tmp_path, config, force=force)
        assert rel not in result.updated_files
        assert result.preserved_conflicts
        assert rel in result.preserved_conflicts
        assert outside.read_text(encoding="utf-8") == "# OUTSIDE_ORIGINAL\n"
        assert link.is_symlink()


def test_plan_and_apply_update_never_create_external_target_of_broken_symlink(
    tmp_path: Path,
) -> None:
    config = ProjectConfig(
        project_name="symlink-broken",
        project_goal="No crear destino externo",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )
    apply_installation(tmp_path, config)
    outside = tmp_path.parent / f"{tmp_path.name}-outside-created"
    assert not outside.exists()

    managed = tmp_path / ".compass/skills/tdd/SKILL.md"
    managed.unlink()
    managed.symlink_to(outside)
    stateless = tmp_path / "CLAUDE.md"
    stateless.unlink()
    stateless.symlink_to(outside)

    for force in (False, True):
        plan = plan_update(tmp_path, config, force=force)
        for rel in (".compass/skills/tdd/SKILL.md", "CLAUDE.md"):
            assert rel in plan.preserved_conflicts
            assert rel not in plan.files_to_update
        result = apply_update(tmp_path, config, force=force)
        assert ".compass/skills/tdd/SKILL.md" not in result.updated_files
        assert "CLAUDE.md" not in result.updated_files
        assert not outside.exists()
        assert managed.is_symlink()
        assert stateless.is_symlink()


def test_plan_and_apply_update_never_write_through_symlinked_parent_directory(
    tmp_path: Path,
) -> None:
    import shutil

    config = ProjectConfig(
        project_name="symlink-parent",
        project_goal="No escapar por directorio padre",
        tech_stack="python",
        target_assistants=("antigravity",),
    )
    apply_installation(tmp_path, config)
    outside_dir = tmp_path.parent / f"{tmp_path.name}-outside-dir"
    outside_dir.mkdir()
    skill_dir = tmp_path / ".compass" / "skills" / "tdd"
    shutil.rmtree(skill_dir)
    skill_dir.symlink_to(outside_dir, target_is_directory=True)

    plan = plan_update(tmp_path, config, force=True)
    rel = ".compass/skills/tdd/SKILL.md"
    assert rel in plan.preserved_conflicts
    assert rel not in plan.files_to_update

    result = apply_update(tmp_path, config, force=True)
    assert rel not in result.updated_files
    assert not (outside_dir / "SKILL.md").exists()


def test_apply_update_preserves_non_utf8_managed_and_stateless_files_without_force(
    tmp_path: Path,
) -> None:
    from compass_harness.core.verifier import verify_harness

    config = ProjectConfig(
        project_name="non-utf8-update",
        project_goal="Conservar bytes no UTF-8 sin force",
        tech_stack="python",
        target_assistants=("antigravity", "claude"),
    )
    apply_installation(tmp_path, config)
    agents = tmp_path / "AGENTS.md"
    claude = tmp_path / "CLAUDE.md"
    original_agents = b"\xff\xfe AGENTS no utf8\n"
    original_claude = b"\xff\xfe CLAUDE no utf8\n"
    agents.write_bytes(original_agents)
    claude.write_bytes(original_claude)

    plan = plan_update(tmp_path, config)
    assert "AGENTS.md" in plan.preserved_conflicts
    assert "CLAUDE.md" in plan.preserved_conflicts
    assert "AGENTS.md" not in plan.files_to_update
    assert "CLAUDE.md" not in plan.files_to_update

    runner = CliRunner()
    without_force = runner.invoke(app, ["update", "--path", str(tmp_path), "--apply"])
    assert without_force.exit_code == 0
    assert agents.read_bytes() == original_agents
    assert claude.read_bytes() == original_claude

    forced = runner.invoke(
        app, ["update", "--path", str(tmp_path), "--apply", "--force"]
    )
    assert forced.exit_code == 0
    assert agents.read_bytes() != original_agents
    assert claude.read_bytes() != original_claude
    assert "\ufffd" not in agents.read_text(encoding="utf-8")
    assert verify_harness(tmp_path).passed is True


def test_cli_update_preview_omits_empty_update_header_and_keeps_force_in_hint(
    tmp_path: Path,
) -> None:
    config = ProjectConfig(
        project_name="preview-nits",
        project_goal="Detalles de preview",
        tech_stack="python",
        target_assistants=("antigravity",),
    )
    apply_installation(tmp_path, config)
    runner = CliRunner()

    preview = runner.invoke(app, ["update", "--path", str(tmp_path), "--preview"])
    assert preview.exit_code == 0
    assert "Archivos de infraestructura a actualizar (Stateless):" not in preview.output

    forced_preview = runner.invoke(
        app, ["update", "--path", str(tmp_path), "--preview", "--force"]
    )
    assert forced_preview.exit_code == 0
    normalized_output = " ".join(forced_preview.output.split())
    assert f'compass update --path "{tmp_path}" --apply --force' in normalized_output


def test_persist_project_config_rejects_symlinked_compass_directory_outside_root(
    tmp_path: Path,
) -> None:
    from compass_harness.core.config_state import persist_project_config

    outside = tmp_path.parent / f"{tmp_path.name}-outside-compass"
    outside.mkdir()
    (tmp_path / ".compass").symlink_to(outside, target_is_directory=True)
    config = ProjectConfig(
        project_name="guard-parent",
        project_goal="No escribir config fuera",
        tech_stack="python",
        target_assistants=("antigravity",),
    )

    persist_project_config(tmp_path, config)

    assert not (outside / "config.json").exists()


def test_cli_update_apply_reports_conflicts_preserved_separately(tmp_path: Path) -> None:
    _config, bundle, state = _build_mixed_update_project(tmp_path)
    runner = CliRunner()

    result = runner.invoke(app, ["update", "--path", str(tmp_path), "--apply"])

    assert result.exit_code == 0
    output = result.output
    assert "[UPDATED] AGENTS.md" in output
    assert "[CONFLICT]" in output
    assert state["customized_sdd"] in output
    assert state["divergent_ui"] in output
    assert state["identical_tdd"] in output
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == bundle["AGENTS.md"]
    assert (tmp_path / state["customized_sdd"]).read_text(encoding="utf-8") == state["sdd_custom"]
    assert (tmp_path / state["divergent_ui"]).read_text(encoding="utf-8") == state["ui_custom"]


