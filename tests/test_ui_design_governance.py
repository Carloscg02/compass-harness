"""Tests para la gobernanza de diseno UI y contratos de diseno en compass-harness."""

from pathlib import Path
import pytest

from compass_harness.core.inspector import (
    ProjectInspection,
    ProjectState,
    inspect_project,
)


def test_inspect_project_backend_pure_has_empty_ui_signals_and_design_files(tmp_path: Path) -> None:
    """Verifica que un proyecto backend puro retorne tuplas vacias para senales UI y diseno."""
    backend_dir = tmp_path / "backend_pure"
    backend_dir.mkdir()
    (backend_dir / "pyproject.toml").write_text('[project]\nname = "backend"\n', encoding="utf-8")
    src_dir = backend_dir / "src"
    src_dir.mkdir()
    (src_dir / "server.py").write_text("print('server')\n", encoding="utf-8")

    result = inspect_project(backend_dir)
    assert result.state == ProjectState.BROWNFIELD
    assert result.detected_stacks == ("python",)
    assert result.detected_ui_signals == ()
    assert result.existing_design_files == ()


def test_inspect_project_detects_ui_signals_from_manifests_and_components(tmp_path: Path) -> None:
    """Verifica la deteccion de senales UI como tailwind, shadcn y componentes frontend."""
    frontend_dir = tmp_path / "frontend_proj"
    frontend_dir.mkdir()
    (frontend_dir / "tailwind.config.js").write_text("module.exports = {};\n", encoding="utf-8")
    (frontend_dir / "components.json").write_text('{"style": "default"}\n', encoding="utf-8")
    src_dir = frontend_dir / "src"
    src_dir.mkdir()
    (src_dir / "Button.tsx").write_text("export const Button = () => <button />;\n", encoding="utf-8")

    result = inspect_project(frontend_dir)
    assert "tailwind" in result.detected_ui_signals
    assert "shadcn-ui" in result.detected_ui_signals
    assert "frontend-components" in result.detected_ui_signals


def test_inspect_project_detects_existing_design_files(tmp_path: Path) -> None:
    """Verifica la deteccion de DESIGN.md y docs/brain/design.md como contratos previos."""
    design_dir = tmp_path / "design_proj"
    design_dir.mkdir()
    (design_dir / "DESIGN.md").write_text("# Design System\n", encoding="utf-8")
    brain_dir = design_dir / "docs" / "brain"
    brain_dir.mkdir(parents=True)
    (brain_dir / "design.md").write_text("# Brain Design\n", encoding="utf-8")

    result = inspect_project(design_dir)
    assert "DESIGN.md" in result.existing_design_files
    assert "docs/brain/design.md" in result.existing_design_files


def test_render_project_bundle_includes_ui_design_skill_with_frontmatter() -> None:
    """Verifica que el bundle incluya .compass/skills/ui-design/SKILL.md con frontmatter valido (CA-2)."""
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    config = ProjectConfig(
        project_name="ui-demo",
        project_goal="Probar gobernanza UI",
        tech_stack="typescript",
    )
    bundle = render_project_bundle(config)

    assert ".compass/skills/ui-design/SKILL.md" in bundle
    skill_content = bundle[".compass/skills/ui-design/SKILL.md"]
    lines = skill_content.strip().splitlines()
    assert lines[0] == "---"
    assert any(line.startswith("name: ui-design") for line in lines[:5])
    assert any(line.startswith("description:") for line in lines[:5])
    closing_indices = [i for i, line in enumerate(lines[1:], start=1) if line == "---"]
    assert len(closing_indices) >= 1


def test_ui_design_skill_content_requirements() -> None:
    """Verifica que ui-design/SKILL.md contenga las secciones y reglas obligatorias (CA-3)."""
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    config = ProjectConfig(
        project_name="ui-demo",
        project_goal="Probar gobernanza UI",
        tech_stack="typescript",
    )
    bundle = render_project_bundle(config)
    skill_content = bundle[".compass/skills/ui-design/SKILL.md"]

    assert "Brownfield" in skill_content or "brownfield" in skill_content.lower()
    assert "Greenfield" in skill_content or "greenfield" in skill_content.lower()
    assert "https://ancient-prompt-design-flow.base44.app/" in skill_content
    assert "precision-dark" in skill_content
    assert "warm-editorial" in skill_content
    assert "telemetry-grid" in skill_content
    assert "neo-brutalist-craft" in skill_content

    # Ley de los 4 estados
    assert "Loading" in skill_content
    assert "Empty" in skill_content
    assert "Error" in skill_content
    assert "Populated" in skill_content

    # Reglas Anti-Slop y Agent Eyes (Semantic DOM + Auto-Bootstrap)
    assert "Anti-Slop" in skill_content or "anti-slop" in skill_content.lower()
    assert "Tokens" in skill_content or "tokens" in skill_content.lower()
    assert "docs/brain/design.md" in skill_content
    assert "ariaSnapshot" in skill_content
    assert "scrollWidth" in skill_content and "clientWidth" in skill_content
    assert "Agent Eyes" in skill_content


def test_agents_md_and_sdd_workflow_contain_ui_gate() -> None:
    """Verifica que AGENTS.md y sdd-workflow/SKILL.md incluyan el UI / Frontend Gate (CA-4)."""
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    config = ProjectConfig(
        project_name="ui-demo",
        project_goal="Probar gobernanza UI",
        tech_stack="typescript",
    )
    bundle = render_project_bundle(config)

    agents_content = bundle["AGENTS.md"]
    assert len(agents_content.splitlines()) < 100
    assert "ui-design" in agents_content
    assert "UI" in agents_content or "Frontend" in agents_content
    assert "docs/brain/design.md" in agents_content

    sdd_content = bundle[".compass/skills/sdd-workflow/SKILL.md"]
    assert "ui-design" in sdd_content
    assert "docs/brain/design.md" in sdd_content


def test_apply_installation_creates_ui_design_symlinks(tmp_path: Path) -> None:
    """Verifica que apply_installation cree el enlace simbolico de ui-design (CA-2)."""
    from compass_harness.core.installer import apply_installation
    from compass_harness.core.renderer import ProjectConfig

    config = ProjectConfig(
        project_name="symlink-demo",
        project_goal="Probar symlinks",
        tech_stack="typescript",
        target_assistants=("antigravity", "claude"),
    )
    apply_installation(tmp_path, config)

    ui_link_agents = tmp_path / ".agents/skills/ui-design"
    assert ui_link_agents.is_symlink()
    assert (ui_link_agents / "SKILL.md").is_file()

    ui_link_claude = tmp_path / ".claude/skills/ui-design"
    assert ui_link_claude.is_symlink()
    assert (ui_link_claude / "SKILL.md").is_file()


def test_verify_harness_without_design_contract_passes(tmp_path: Path) -> None:
    """Verifica que un proyecto sin docs/brain/design.md pase con has_design_contract=False (CA-5)."""
    from typer.testing import CliRunner
    from compass_harness.cli import app
    from compass_harness.core.installer import apply_installation
    from compass_harness.core.renderer import ProjectConfig
    from compass_harness.core.verifier import verify_harness

    config = ProjectConfig(
        project_name="backend-service",
        project_goal="API backend",
        tech_stack="python",
    )
    apply_installation(tmp_path, config)

    report = verify_harness(tmp_path)
    assert report.is_installed is True
    assert report.has_design_contract is False
    assert report.passed is True

    runner = CliRunner()
    result = runner.invoke(app, ["status", "--path", str(tmp_path)])
    assert result.exit_code == 0
    assert "Contrato UI (design.md): No requerido / Inactivo" in result.stdout


def test_verify_harness_with_valid_design_contract(tmp_path: Path) -> None:
    """Verifica que un docs/brain/design.md valido active el contrato y pase la verificacion (CA-5)."""
    from typer.testing import CliRunner
    from compass_harness.cli import app
    from compass_harness.core.installer import apply_installation
    from compass_harness.core.renderer import ProjectConfig
    from compass_harness.core.verifier import verify_harness

    config = ProjectConfig(
        project_name="frontend-app",
        project_goal="App web",
        tech_stack="typescript",
    )
    apply_installation(tmp_path, config)

    design_content = """# Design Contract: frontend-app

## 1. Aesthetic Direction
Precision dark theme with clean surfaces.

## 2. Design Tokens
- surface: #121212
- text-primary: #FFFFFF
- border-subtle: #2A2A2A

## 3. Typography & Spacing
- Font sans: Inter
- Tabular figures for telemetry

## 4. Component & Anti-Slop Rules
- 4 states mandatory: Loading, Empty, Error, Populated
"""
    (tmp_path / "docs/brain/design.md").write_text(design_content, encoding="utf-8")

    report = verify_harness(tmp_path)
    assert report.has_design_contract is True
    assert report.has_agent_eyes is False
    assert report.passed is True

    runner = CliRunner()
    result = runner.invoke(app, ["status", "--path", str(tmp_path)])
    assert result.exit_code == 0
    assert "Contrato UI (design.md): Activo" in result.stdout
    assert "Aviso UI: Contrato UI activo pero E2E / Agent Eyes esta en N/A" in result.stdout


def test_verify_harness_design_contract_budget_exceeded(tmp_path: Path) -> None:
    """Verifica que docs/brain/design.md con mas de 80 lineas falle con BUDGET_EXCEEDED (CA-5)."""
    from typer.testing import CliRunner
    from compass_harness.cli import app
    from compass_harness.core.installer import apply_installation
    from compass_harness.core.renderer import ProjectConfig
    from compass_harness.core.verifier import verify_harness

    config = ProjectConfig(
        project_name="bloated-design",
        project_goal="App con exceso de diseno",
        tech_stack="typescript",
    )
    apply_installation(tmp_path, config)

    # Generar 85 lineas incluyendo tokens y typography
    lines = [
        "# Design Contract",
        "## 1. Aesthetic Direction",
        "## 2. Design Tokens",
        "Tokens list:",
    ]
    lines.extend([f"- token-{i}: value-{i}" for i in range(80)])
    lines.extend([
        "## 3. Typography & Spacing",
        "Font settings",
        "## 4. Component Rules",
    ])
    assert len(lines) > 80

    (tmp_path / "docs/brain/design.md").write_text("\n".join(lines), encoding="utf-8")

    report = verify_harness(tmp_path)
    assert report.has_design_contract is True
    assert report.passed is False
    assert any(i.code == "BUDGET_EXCEEDED" and i.path == "docs/brain/design.md" for i in report.issues)

    runner = CliRunner()
    result = runner.invoke(app, ["check", "--path", str(tmp_path)])
    assert result.exit_code == 1
    assert "BUDGET_EXCEEDED" in result.stdout


def test_verify_harness_design_contract_incomplete(tmp_path: Path) -> None:
    """Verifica que docs/brain/design.md sin tokens o typography falle con INCOMPLETE_DESIGN_CONTRACT (CA-5)."""
    from typer.testing import CliRunner
    from compass_harness.cli import app
    from compass_harness.core.installer import apply_installation
    from compass_harness.core.renderer import ProjectConfig
    from compass_harness.core.verifier import verify_harness

    config = ProjectConfig(
        project_name="incomplete-design",
        project_goal="App con diseno incompleto",
        tech_stack="typescript",
    )
    apply_installation(tmp_path, config)

    incomplete_content = """# Design Contract

## 1. Aesthetic Direction
Solo direccion estetica basica sin secciones requeridas.
"""
    (tmp_path / "docs/brain/design.md").write_text(incomplete_content, encoding="utf-8")

    report = verify_harness(tmp_path)
    assert report.has_design_contract is True
    assert report.passed is False
    assert any(i.code == "INCOMPLETE_DESIGN_CONTRACT" and i.path == "docs/brain/design.md" for i in report.issues)

    runner = CliRunner()
    result = runner.invoke(app, ["check", "--path", str(tmp_path)])
    assert result.exit_code == 1
    assert "INCOMPLETE_DESIGN_CONTRACT" in result.stdout


def test_web_direction_reaches_the_skill_and_sdd_without_filling_the_router() -> None:
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    bundle = render_project_bundle(ProjectConfig("estudio", "Publicar un catálogo", "html"))
    skill = bundle[".compass/skills/ui-design/SKILL.md"]
    workflow = bundle[".compass/skills/sdd-workflow/SKILL.md"]
    router = bundle["AGENTS.md"]
    # Las rutas de activación deben remitir a una sección real de la skill instalada.
    title = "Dirección web"
    for entry in (router, workflow):
        assert ".compass/skills/ui-design/SKILL.md" in entry
        assert f"«{title}»" in entry
        assert "ODD" in entry
    assert "visual-check" in workflow and "preferencias estéticas" in workflow
    activation, separator, body = skill.partition(f"\n## {title}")
    assert separator and "arreglo local" in activation and "zona afectada" in activation
    section = body.partition("\n## ")[0]
    for heading in (
        "Antes de maquetar",
        "Construir una página reconocible",
        "Revisión antes de enseñar la primera versión",
    ):
        assert f"### {heading}" in section
        assert heading not in router
    assert "referencia nueva" in section and "portada" in section
    assert "vuelve a comprobar" in section and "visual-check" in section
    policy = skill.split("### 5.3")[-1]
    assert "Sin `COMPASS_ARTIFACTS_DIR`" in policy and "revisión visual" in policy
    assert "Prueba Observada" in section and "capturas" in section
    assert "docs/brain/design.md" not in bundle


def test_visual_check_requires_real_capture_and_separates_dom_checks_in_three_assets() -> None:
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    config = ProjectConfig("estudio", "Publicar un catálogo", "html")
    bundle = render_project_bundle(config)
    router = bundle["AGENTS.md"]
    workflow = bundle[".compass/skills/sdd-workflow/SKILL.md"]
    skill = bundle[".compass/skills/ui-design/SKILL.md"]

    for content in (router, workflow, skill):
        assert "visual-check" in content
        assert "captura real" in content.lower()
        assert "FTD" in content and "SDD" in content and "ODD" in content
        assert "1–2" in content or "1-2" in content or "1 o 2" in content
        assert "DOM" in content and ("píxel" in content.lower() or "pixel" in content.lower())
        assert "ariaSnapshot" in content
        assert "scrollWidth" in content and "clientWidth" in content
        assert "tokens" in content.lower()
        assert "consola" in content.lower()
        assert "por sí solas" in content.lower() or "por si solas" in content.lower()
        assert "vista" in content.lower()
        assert "viewport" in content.lower()
        assert "acción" in content.lower() or "accion" in content.lower()
        assert "resultado" in content.lower()
        assert "Prueba Observada" in content
        assert "pendiente" in content.lower()
        assert "contexto" in content.lower()

    assert "portátil" in workflow.lower() or "portatil" in workflow.lower()
    assert "VPS" in workflow and "T3" in workflow and "Factory" in workflow

    # Las imágenes selectivas se inspeccionan y se muestran al usuario en la entrega.
    for content in (router, workflow, skill):
        low = content.lower()
        assert "inspecc" in low
        assert "muestra" in low or "mostrar" in low or "enseñar" in low or "mostradas" in low
        assert "entrega" in low
    # El ahorro de contexto no desaconseja las capturas selectivas.
    for content in (router, workflow, skill):
        low = content.lower()
        assert "masiv" in low or "gigante" in low
        assert "no desaconseja" in low or "sin desaconsejar" in low or "no las desaconseja" in low


def test_ui_design_5_3_uses_one_gitignored_temp_folder_and_optional_factory_staging() -> None:
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    bundle = render_project_bundle(ProjectConfig("estudio", "Publicar un catálogo", "html"))
    skill = bundle[".compass/skills/ui-design/SKILL.md"]
    policy = skill.split("### 5.3")[-1]
    low = policy.lower()

    assert "test-results/visual/" in policy
    assert "una única carpeta temporal local" in low or "única carpeta temporal" in low
    assert "ignorada por git" in low
    assert "limpia" in low or "vacía" in low or "vacia" in low
    assert "antes de escribir" in low or "inicio de cada lote" in low or "inicio del lote" in low
    assert "sin historial" in low and "carpetas por tarea" in low
    assert "git check-ignore" in policy
    assert "nunca" in low and ("directorio padre" in low or "staging" in low)
    assert "ningún comando de harness" in low or "ningun comando de harness" in low
    assert "Sin `COMPASS_ARTIFACTS_DIR`" in policy
    assert "captura local" in low
    assert "copia" in low and "staging de factory" in low
    assert "datos privados" in low and "credenciales" in low
    assert ("antes/después" in low or "antes/despues" in low) and "bajo demanda" in low
    assert "refactors" in low and "ux" in low
    assert "misma escena" in low and "viewport" in low
    assert "destinos temporales separados" in low
    assert "antes.png" in policy and "despues.png" in policy
    assert "sin limpiar entre ambas" in low
    assert "revisión visual" in low


def test_sdd_workflow_recommends_visual_check_capture_objective_compatibly() -> None:
    from compass_harness.core.renderer import ProjectConfig, render_project_bundle

    bundle = render_project_bundle(ProjectConfig("estudio", "Publicar un catálogo", "html"))
    assert len(bundle) == 13
    workflow = bundle[".compass/skills/sdd-workflow/SKILL.md"]

    assert "objetivo" in workflow.lower()
    assert "capture:<slug>" in workflow
    assert "capture:<slug-a>,capture:<slug-b>" in workflow
    assert "capture:carrito-movil,capture:carrito-escritorio" in workflow
    assert "[a-z0-9][a-z0-9-]{0,63}" in workflow
    assert ".spec.ts" in workflow
    assert "históricos" in workflow or "historicos" in workflow
    assert "validaciones bloqueantes" in workflow.lower()


def test_update_restores_web_guidance_without_replacing_brand(tmp_path: Path) -> None:
    import hashlib
    import json

    from compass_harness.core.installer import apply_installation
    from compass_harness.core.renderer import ProjectConfig
    from compass_harness.core.updater import apply_update

    config = ProjectConfig(
        "galeria", "Visitar exposiciones", "html",
        target_assistants=("codex", "antigravity", "claude", "cursor"),
    )
    apply_installation(tmp_path, config)
    path = ".compass/skills/ui-design/SKILL.md"
    installed = (tmp_path / path).read_bytes()
    assert "Dirección web" in installed.decode()
    old_version = "# Versión anterior\n"
    (tmp_path / path).write_text(old_version, encoding="utf-8")
    config_path = tmp_path / ".compass" / "config.json"
    data = json.loads(config_path.read_text(encoding="utf-8"))
    data["managed_file_hashes"][path] = hashlib.sha256(old_version.encode("utf-8")).hexdigest()
    config_path.write_text(json.dumps(data), encoding="utf-8")
    design = tmp_path / "docs/brain/design.md"
    original = "## Design Tokens\nArcilla\n## Typography\nSerif\n".encode()
    design.write_bytes(original)

    assert path in apply_update(tmp_path, config).updated_files
    for folder in (".agents", ".claude", ".cursor"):
        assert (tmp_path / folder / "skills/ui-design/SKILL.md").read_bytes() == installed
    assert path in apply_update(tmp_path, config).skipped_files
    assert design.read_bytes() == original
