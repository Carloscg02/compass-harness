"""Tests para el contrato portable de contexto operativo bajo demanda (Spec 10)."""

from pathlib import Path
import shutil

from typer.testing import CliRunner

from compass_harness.cli import app
from compass_harness.core import (
    ProjectConfig,
    apply_installation,
    apply_update,
    plan_update,
    render_operation_sheet_md,
    render_operations_index_md,
    render_project_bundle,
    verify_harness,
)
from compass_harness.core.verifier import OPERATIONS_INDEX_MAX_LINES
from compass_harness.core.renderer import (
    render_operation_sheet_md as renderer_render_operation_sheet_md,
    render_operations_index_md as renderer_render_operations_index_md,
)
from compass_harness.templates.brain_assets import (
    render_operation_sheet_md as template_render_operation_sheet_md,
    render_operations_index_md as template_render_operations_index_md,
)


def _sample_config() -> ProjectConfig:
    return ProjectConfig(
        project_name="ops-demo",
        project_goal="Servicio con despliegues multi-entorno",
        tech_stack="python + fastapi",
    )


def test_operations_templates_reexported_and_bundle_stays_13_paths() -> None:
    config = _sample_config()

    assert render_operations_index_md is renderer_render_operations_index_md
    assert render_operations_index_md is template_render_operations_index_md
    assert render_operation_sheet_md is renderer_render_operation_sheet_md
    assert render_operation_sheet_md is template_render_operation_sheet_md

    bundle = render_project_bundle(config)
    assert len(bundle) == 13
    assert "docs/brain/operations/index.md" not in bundle


def test_render_operations_index_md_contract_and_line_budget() -> None:
    config = _sample_config()
    content = render_operations_index_md(config)
    lines = content.splitlines()

    assert len(lines) <= 80
    assert config.project_name in content
    low = content.lower()
    assert "tema" in low
    assert "tareas aplicables" in low
    assert "entorno" in low
    assert "ficha" in low
    assert "ejemplo" in low
    assert "valor declarado" in low
    assert "hecho observado" in low
    assert "env:" in low and "secret:" in low
    assert "no concede acceso" in low or "no autoriza" in low


def test_render_operation_sheet_md_contract_and_metadata() -> None:
    content = render_operation_sheet_md(
        topic="despliegue-api",
        environment="staging",
        authorized_source="kubectl get deploy -n staging + panel CI",
    )
    low = content.lower()

    assert "despliegue-api" in content
    assert "staging" in content
    assert "kubectl get deploy -n staging + panel CI" in content
    assert "tema" in low
    assert "tareas aplicables" in low
    assert "entorno" in low
    assert "fuente autorizada" in low
    assert "ejemplo" in low
    assert "valor declarado" in low
    assert "hecho observado" in low
    assert "fecha" in low
    assert "vigencia" in low
    assert "ausente" in low and "vencido" in low and "contradictorio" in low
    assert "env:" in low and "secret:" in low
    assert "no concede acceso" in low or "no autoriza" in low


def test_skills_include_on_demand_operational_context_rules() -> None:
    bundle = render_project_bundle(_sample_config())
    sdd_skill = bundle[".compass/skills/sdd-workflow/SKILL.md"]
    architect_skill = bundle[".compass/skills/project-architect/SKILL.md"]

    sdd_low = sdd_skill.lower()
    assert "docs/brain/operations/index.md" in sdd_low
    assert "ejemplo" in sdd_low
    assert "hecho observado" in sdd_low
    assert "ausente" in sdd_low and "vencido" in sdd_low and "contradictorio" in sdd_low
    assert "docs/brain/handoff.md" in sdd_low
    assert "odd" in sdd_low

    arch_low = architect_skill.lower()
    assert "docs/brain/operations/index.md" in arch_low
    assert "docs/brain/index.md" in arch_low


def test_plan_update_and_apply_update_preserve_operations_directory(tmp_path: Path) -> None:
    config = _sample_config()
    apply_installation(tmp_path, config)

    ops_dir = tmp_path / "docs" / "brain" / "operations"
    (ops_dir / "prod").mkdir(parents=True, exist_ok=True)
    ops_index = ops_dir / "index.md"
    staging_sheet = ops_dir / "staging.md"
    prod_sheet = ops_dir / "prod" / "health.md"

    ops_index_text = "# Indice Operativo Custom\n- [staging](staging.md)\n"
    staging_text = "# Staging\n- Entorno: staging\n- Fuente autorizada: CI\n- Ejemplo: curl\n"
    prod_text = "# Prod Health\n- Entorno: production\n- Fuente autorizada: runbook\n- Valor declarado: /healthz\n"

    ops_index.write_text(ops_index_text, encoding="utf-8")
    staging_sheet.write_text(staging_text, encoding="utf-8")
    prod_sheet.write_text(prod_text, encoding="utf-8")

    plan = plan_update(tmp_path, config)
    assert "docs/brain/operations/index.md" in plan.preserved_files
    assert "docs/brain/operations/staging.md" in plan.preserved_files
    assert "docs/brain/operations/prod/health.md" in plan.preserved_files
    assert "docs/brain/operations/index.md" not in plan.files_to_update

    # Doble ejecucion de compass update --apply y con --force
    (tmp_path / "AGENTS.md").write_text("# Obsolete\n", encoding="utf-8")
    runner = CliRunner()
    res1 = runner.invoke(app, ["update", "--path", str(tmp_path), "--apply"])
    assert res1.exit_code == 0
    res2 = runner.invoke(app, ["update", "--path", str(tmp_path), "--apply"])
    assert res2.exit_code == 0
    res_force = runner.invoke(app, ["update", "--path", str(tmp_path), "--apply", "--force"])
    assert res_force.exit_code == 0

    update_res = apply_update(tmp_path, config, force=True)
    assert "docs/brain/operations/staging.md" in update_res.preserved_files
    assert ops_index.read_text(encoding="utf-8") == ops_index_text
    assert staging_sheet.read_text(encoding="utf-8") == staging_text
    assert prod_sheet.read_text(encoding="utf-8") == prod_text
    assert "docs/brain/operations/index.md" in (tmp_path / ".compass" / "skills" / "sdd-workflow" / "SKILL.md").read_text(encoding="utf-8")


def test_cli_init_apply_brownfield_preserves_existing_operations(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'bf-app'\n", encoding="utf-8")
    ops_dir = tmp_path / "docs" / "brain" / "operations"
    ops_dir.mkdir(parents=True, exist_ok=True)
    custom_ops_index = ops_dir / "index.md"
    custom_prod = ops_dir / "production.md"
    index_body = "# Operaciones Brownfield\n- [production](production.md)\n"
    prod_body = "# Production\n- Entorno: production\n- Fuente autorizada: SRE\n- Valor declarado: api.internal\n"
    custom_ops_index.write_text(index_body, encoding="utf-8")
    custom_prod.write_text(prod_body, encoding="utf-8")

    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "init",
            "--path",
            str(tmp_path),
            "--name",
            "bf-app",
            "--goal",
            "Brownfield con fichas operativas",
            "--apply",
        ],
    )
    assert res.exit_code == 0
    assert (tmp_path / "AGENTS.md").is_file()
    assert custom_ops_index.read_text(encoding="utf-8") == index_body
    assert custom_prod.read_text(encoding="utf-8") == prod_body


def test_two_environments_isolated_and_clean_worktree_simulation(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    config = _sample_config()
    apply_installation(repo, config)

    # Enlace O(1) en docs/brain/index.md
    brain_index = repo / "docs" / "brain" / "index.md"
    brain_index.write_text(
        brain_index.read_text(encoding="utf-8")
        + "\n- [`operations/index.md`](operations/index.md) - Contexto operativo bajo demanda.\n",
        encoding="utf-8",
    )

    ops_dir = repo / "docs" / "brain" / "operations"
    ops_dir.mkdir(parents=True, exist_ok=True)
    (ops_dir / "index.md").write_text(
        "# Indice Operativo\n\n"
        "| Tema | Tareas aplicables | Entorno | Ficha |\n"
        "|---|---|---|---|\n"
        "| staging-api | despliegue, salud | staging | [staging](staging.md) |\n"
        "| prod-api | despliegue, salud | production | [production](production.md) |\n",
        encoding="utf-8",
    )
    (ops_dir / "staging.md").write_text(
        render_operation_sheet_md("staging-api", "staging", "CI pipeline + env:STAGING_HOST"),
        encoding="utf-8",
    )
    (ops_dir / "production.md").write_text(
        render_operation_sheet_md("prod-api", "production", "SRE runbook + env:PROD_HOST"),
        encoding="utf-8",
    )

    # Simular archivo local privado no versionado (.env.local) que NO viaja a un worktree limpio
    (repo / ".env.local").write_text("STAGING_TOKEN=local-only-value\n", encoding="utf-8")

    # Simular handoff breve sin volcar valores ni secretos
    handoff = repo / "docs" / "brain" / "handoff.md"
    assert len(handoff.read_text(encoding="utf-8").splitlines()) <= 30
    assert "STAGING_HOST" not in handoff.read_text(encoding="utf-8")
    assert "local-only-value" not in handoff.read_text(encoding="utf-8")

    # Simular worktree limpio copiando solo lo versionado (sin .env.local)
    worktree = tmp_path / "clean-worktree"
    shutil.copytree(repo, worktree, ignore=shutil.ignore_patterns(".env.local"))
    assert not (worktree / ".env.local").exists()
    staging_wt = (worktree / "docs" / "brain" / "operations" / "staging.md").read_text(encoding="utf-8")
    prod_wt = (worktree / "docs" / "brain" / "operations" / "production.md").read_text(encoding="utf-8")
    assert "staging" in staging_wt and "production" not in staging_wt
    assert "production" in prod_wt and "staging" not in prod_wt


def _init_project_with_ops(tmp_path: Path) -> Path:
    config = _sample_config()
    apply_installation(tmp_path, config)
    brain_index = tmp_path / "docs" / "brain" / "index.md"
    brain_index.write_text(
        brain_index.read_text(encoding="utf-8")
        + "\n- [`operations/index.md`](operations/index.md) - Contexto operativo bajo demanda.\n",
        encoding="utf-8",
    )
    ops_dir = tmp_path / "docs" / "brain" / "operations"
    (ops_dir / "prod").mkdir(parents=True, exist_ok=True)
    (ops_dir / "index.md").write_text(
        "# Indice Operativo\n\n"
        "- [staging](staging.md)\n"
        "- [prod-health](prod/health.md)\n"
        "- [runbook](https://example.com/runbook)\n"
        "- [seccion](#reglas)\n"
        "- [contacto](mailto:ops@example.com)\n\n"
        "```markdown\n"
        "- [ignorado](no-existe-en-cerca.md)\n"
        "```\n",
        encoding="utf-8",
    )
    (ops_dir / "staging.md").write_text(
        render_operation_sheet_md("staging-api", "staging", "CI pipeline"),
        encoding="utf-8",
    )
    (ops_dir / "prod" / "health.md").write_text(
        "# Ficha: health\n"
        "- Environment: production\n"
        "- Authorized Source: SRE dashboard\n"
        "- Declared: /healthz\n"
        "- Secret ref: `secret:prod_api_key`\n",
        encoding="utf-8",
    )
    return tmp_path


def test_verifier_without_operations_and_empty_operations_dir(tmp_path: Path) -> None:
    apply_installation(tmp_path, _sample_config())
    report = verify_harness(tmp_path)
    assert report.passed is True
    assert report.has_operations_context is False

    # Directorio operations/ vacio sin archivos .md tambien mantiene compatibilidad total
    (tmp_path / "docs" / "brain" / "operations").mkdir(parents=True, exist_ok=True)
    report_empty_dir = verify_harness(tmp_path)
    assert report_empty_dir.passed is True
    assert report_empty_dir.has_operations_context is False

    runner = CliRunner()
    status_res = runner.invoke(app, ["status", "--path", str(tmp_path)])
    assert status_res.exit_code == 0
    assert "Contexto operativo (operations/): No configurado / Opcional" in status_res.stdout
    check_res = runner.invoke(app, ["check", "--path", str(tmp_path)])
    assert check_res.exit_code == 0


def test_verifier_and_cli_pass_with_valid_operations_context(tmp_path: Path) -> None:
    root = _init_project_with_ops(tmp_path)
    report = verify_harness(root)

    assert OPERATIONS_INDEX_MAX_LINES == 80
    assert report.passed is True
    assert report.has_operations_context is True
    assert report.issues == ()

    # La plantilla render_operations_index_md tambien supera verify_harness limpiamente
    (root / "docs" / "brain" / "operations" / "index.md").write_text(
        render_operations_index_md(_sample_config()),
        encoding="utf-8",
    )
    template_report = verify_harness(root)
    assert template_report.passed is True
    assert template_report.has_operations_context is True

    # Restaurar indice con enlaces para probar CLI
    (root / "docs" / "brain" / "operations" / "index.md").write_text(
        "# Indice Operativo\n- [staging](staging.md)\n- [prod-health](prod/health.md)\n",
        encoding="utf-8",
    )

    runner = CliRunner()
    status_res = runner.invoke(app, ["status", "--path", str(root)])
    assert status_res.exit_code == 0
    assert "Contexto operativo (operations/): Activo" in status_res.stdout

    check_res = runner.invoke(app, ["check", "--path", str(root)])
    assert check_res.exit_code == 0
    assert "COMPASS_CHECK_PASSED" in check_res.stdout


def test_verifier_detects_ops_index_bloat_and_unlinked(tmp_path: Path) -> None:
    root = _init_project_with_ops(tmp_path)
    brain_index = root / "docs" / "brain" / "index.md"
    base_text = brain_index.read_text(encoding="utf-8")

    # Caso 1: > 1 linea con operations/
    brain_index.write_text(
        base_text + "- [staging](operations/staging.md)\n",
        encoding="utf-8",
    )
    bloat_report = verify_harness(root)
    assert bloat_report.passed is False
    assert any(i.code == "OPS_INDEX_BLOAT" and i.path == "docs/brain/index.md" for i in bloat_report.issues)

    # Caso 2: no enlaza operations/index.md
    brain_index.write_text(
        "\n".join(line for line in base_text.splitlines() if "operations/" not in line) + "\n",
        encoding="utf-8",
    )
    unlinked_report = verify_harness(root)
    assert unlinked_report.passed is False
    assert any(i.code == "OPS_INDEX_UNLINKED" for i in unlinked_report.issues)

    # Caso 3: fichas sin operations/index.md
    (root / "docs" / "brain" / "operations" / "index.md").unlink()
    missing_ops_idx = verify_harness(root)
    assert missing_ops_idx.passed is False
    assert any(
        i.code == "OPS_INDEX_UNLINKED" and i.path == "docs/brain/operations/index.md"
        for i in missing_ops_idx.issues
    )


def test_verifier_detects_ops_budget_exceeded_and_broken_links(tmp_path: Path) -> None:
    root = _init_project_with_ops(tmp_path)
    ops_index = root / "docs" / "brain" / "operations" / "index.md"
    lines = ["# Indice Operativo", "- [inexistente](no-existe.md)"] + [f"- fila {i}" for i in range(85)]
    ops_index.write_text("\n".join(lines) + "\n", encoding="utf-8")

    report = verify_harness(root)
    assert report.passed is False
    codes = {(i.code, i.path) for i in report.issues}
    assert ("BUDGET_EXCEEDED", "docs/brain/operations/index.md") in codes
    assert ("BROKEN_OPS_LINK", "docs/brain/operations/index.md") in codes


def test_verifier_detects_invalid_ops_sheet(tmp_path: Path) -> None:
    root = _init_project_with_ops(tmp_path)
    bad_sheet = root / "docs" / "brain" / "operations" / "staging.md"

    # Falta entorno, fuente autorizada y clasificacion
    bad_sheet.write_text("# Ficha incompleta\nSolo texto libre.\n", encoding="utf-8")
    report_missing_meta = verify_harness(root)
    assert report_missing_meta.passed is False
    assert any(
        i.code == "INVALID_OPS_SHEET" and i.path == "docs/brain/operations/staging.md"
        for i in report_missing_meta.issues
    )

    # Declara Hecho observado sin fecha ni vigencia
    bad_sheet.write_text(
        "# Ficha\n- Entorno: staging\n- Fuente autorizada: CI\n### Hecho observado\n- Estado: OK\n",
        encoding="utf-8",
    )
    report_missing_ttl = verify_harness(root)
    assert report_missing_ttl.passed is False
    assert any(
        i.code == "INVALID_OPS_SHEET" and i.path == "docs/brain/operations/staging.md"
        for i in report_missing_ttl.issues
    )


def test_verifier_detects_secrets_and_private_paths_in_operations(tmp_path: Path) -> None:
    root = _init_project_with_ops(tmp_path)
    ops_index = root / "docs" / "brain" / "operations" / "index.md"
    staging = root / "docs" / "brain" / "operations" / "staging.md"

    # Secreto literal en sheet + ruta privada en operations/index.md
    staging.write_text(
        render_operation_sheet_md("staging-api", "staging", "CI")
        + "\npassword = \"supersecreto123\"\ntoken: ghp_1234567890abcdefghij123456\n",
        encoding="utf-8",
    )
    ops_index.write_text(
        ops_index.read_text(encoding="utf-8") + "\n- Ruta local: /home/carlos/secrets/key.pem\n",
        encoding="utf-8",
    )

    report = verify_harness(root)
    assert report.passed is False
    secret_paths = {i.path for i in report.issues if i.code == "OPS_SECRET_OR_PRIVATE_PATH"}
    assert "docs/brain/operations/staging.md" in secret_paths
    assert "docs/brain/operations/index.md" in secret_paths

    # Tambien detectar rutas macOS/Windows, tokens sk- y claves privadas sin exponer el valor literal
    staging.write_text(
        render_operation_sheet_md("staging-api", "staging", "CI")
        + "\nRuta mac: /Users/alice/dev/app\nRuta win: C:\\Users\\bob\\app\n"
        + "api_key: sk-proj1234567890abcdefghij\n"
        + "password = \"supersecreto123\"\n"
        + "-----BEGIN RSA PRIVATE KEY-----\n",
        encoding="utf-8",
    )
    ops_index.write_text("# Indice\n- [staging](staging.md)\n", encoding="utf-8")
    runner = CliRunner()
    check_res = runner.invoke(app, ["check", "--path", str(root)])
    assert check_res.exit_code == 1
    assert "OPS_SECRET_OR_PRIVATE_PATH" in check_res.stdout
    assert "supersecreto123" not in check_res.stdout
    assert "sk-proj1234567890abcdefghij" not in check_res.stdout
    assert "BEGIN RSA PRIVATE KEY" not in check_res.stdout


