"""Motor de auditoria y verificacion del arnes de ingenieria (Compass Verifier)."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Optional

from compass_harness.core.config_state import (
    LocalFileStatus,
    TemplateStatus,
    classify_managed_files,
    extract_project_config,
    inspect_local_file,
    load_managed_hashes,
    project_config_from_dict,
    read_config_dict,
    read_local_text,
)
from compass_harness.core.renderer import render_project_bundle

REQUIRED_BRAIN_FILES: tuple[str, ...] = (
    "AGENTS.md",
    "docs/brain/index.md",
    "docs/brain/architecture.md",
    "docs/brain/handoff.md",
    "docs/brain/decisions/index.md",
)
AGENTS_MAX_LINES = 99
HANDOFF_MAX_LINES = 30
DESIGN_MAX_LINES = 80
OPERATIONS_INDEX_MAX_LINES = 80
ASSISTANT_SKILL_DIRS: tuple[str, ...] = (
    ".agents/skills",
    ".claude/skills",
    ".cursor/skills",
)
TASK_HEADER_PATTERN = re.compile(r"^(?:[-*]|#{1,6})\s*\[([ xX])\]\s*(.*)$")
UNPARSED_CLOSED_TASK_PATTERN = re.compile(r"^(?:(?:\d+[.)]|#{7,}|\+)\s*)?\[([xX])\]\s*(.*)$")
CODE_FENCE_OPEN_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
OBSERVED_PROOF_HEADER_PATTERN = re.compile(
    r"^\s*(?:-\s*)?(?:\*{0,2}|#{1,6}\s*)(?:Prueba Observada|Observed Proof)\*{0,2}\s*:",
    re.IGNORECASE,
)
MARKDOWN_LINK_PATTERN = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
INLINE_CODE_SPAN_PATTERN = re.compile(r"`[^`]*`")
OPS_PRIVATE_KEY_PATTERN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
OPS_KNOWN_TOKEN_PATTERN = re.compile(
    r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
)
OPS_CREDENTIAL_PATTERN = re.compile(
    r"(?im)\b(?:password|passwd|api_key|apikey|token|bearer)\b\s*[:=]\s*[\"']?(?!<|\$\{|\$\(|env:|secret:|vault:|placeholder|example|ejemplo|none|n/a|pendiente|\*)([^\s\"'`]{6,})"
)
OPS_SECRET_ASSIGN_PATTERN = re.compile(
    r"(?im)\bsecret\b(?:\s*=\s*|\s*:\s+|\s*:\s*[\"'])[\"']?(?!<|\$\{|\$\(|env:|secret:|vault:|placeholder|example|ejemplo|none|n/a|pendiente|\*)([^\s\"'`]{6,})"
)
OPS_PRIVATE_PATH_PATTERN = re.compile(
    r"(?:/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/|C:\\Users\\[A-Za-z0-9._-]+\\)"
)
PREPARATION_DECLARATIONS: tuple[tuple[str, str, str], ...] = (
    ("test_command", "Unit & Integration Tests", "tests"),
    ("lint_command", "Static / Lint Gate", "lint"),
    ("e2e_command", "E2E / Browser UI Tests", "navegador"),
)


@dataclass(frozen=True)
class SpecProgress:
    """Progreso de implementacion de una feature segun su spec y tasks.md."""

    spec_id: str
    has_spec_md: bool = False
    has_plan_md: bool = False
    has_tasks_md: bool = False
    total_tasks: int = 0
    completed_tasks: int = 0
    tasks_missing_proof: tuple[str, ...] = ()


@dataclass(frozen=True)
class CheckIssue:
    """Problema o incumplimiento detectado durante la auditoria."""

    code: str
    path: str
    message: str


@dataclass(frozen=True)
class HarnessReport:
    """Resultado consolidado de la auditoria del arnes."""

    is_installed: bool
    present_brain_files: tuple[str, ...] = ()
    missing_brain_files: tuple[str, ...] = ()
    installed_skills: tuple[str, ...] = ()
    active_symlinks: tuple[str, ...] = ()
    broken_symlinks: tuple[str, ...] = ()
    specs_progress: tuple[SpecProgress, ...] = ()
    issues: tuple[CheckIssue, ...] = ()
    has_design_contract: bool = False
    has_agent_eyes: bool = False
    has_operations_context: bool = False
    warnings: tuple[CheckIssue, ...] = ()

    @property
    def passed(self) -> bool:
        """Indica si el arnes esta completamente instalado y sin incidencias."""
        return self.is_installed and len(self.issues) == 0


def _open_fence_marker(line: str) -> Optional[tuple[str, int]]:
    """Detecta la apertura de una valla de codigo cercada (``` o ~~~) y retorna (char, len)."""
    match = CODE_FENCE_OPEN_PATTERN.match(line)
    if not match:
        return None
    fence = match.group(1)
    info_string = match.group(2)
    # CommonMark: una valla de backticks no puede contener backticks en su info string.
    if fence[0] == "`" and "`" in info_string:
        return None
    return (fence[0], len(fence))


def _is_fence_close(line: str, fence_char: str, fence_len: int) -> bool:
    """Determina si una linea cierra la valla de codigo activa."""
    return bool(re.match(rf"^\s*{re.escape(fence_char)}{{{fence_len},}}\s*$", line))


def _parse_tasks_with_diagnostics(
    content: str,
) -> tuple[list[tuple[bool, str, list[tuple[str, bool]]]], list[tuple[int, str]]]:
    """Parsea tasks.md excluyendo cercas de codigo y reportando marcas [x] no soportadas."""
    tasks: list[tuple[bool, str, list[tuple[str, bool]]]] = []
    unparsed_markers: list[tuple[int, str]] = []
    current_task: Optional[tuple[bool, str, list[tuple[str, bool]]]] = None
    active_fence: Optional[tuple[str, int]] = None

    for line_no, line in enumerate(content.splitlines(), start=1):
        if active_fence is not None:
            fence_char, fence_len = active_fence
            if current_task is not None:
                current_task[2].append((line, True))
            if _is_fence_close(line, fence_char, fence_len):
                active_fence = None
            continue

        opened_fence = _open_fence_marker(line)
        if opened_fence is not None:
            active_fence = opened_fence
            if current_task is not None:
                current_task[2].append((line, True))
            continue

        stripped = line.strip()
        task_match = TASK_HEADER_PATTERN.match(stripped)
        if task_match:
            if current_task is not None:
                tasks.append(current_task)
            is_done = task_match.group(1).lower() == "x"
            title = task_match.group(2).strip()
            current_task = (is_done, title, [])
        elif UNPARSED_CLOSED_TASK_PATTERN.match(stripped):
            unparsed_markers.append((line_no, stripped))
        elif current_task is not None:
            current_task[2].append((line, False))

    if current_task is not None:
        tasks.append(current_task)

    return tasks, unparsed_markers


def _parse_tasks_file(content: str) -> list[tuple[bool, str, list[str]]]:
    """Parsea el contenido de tasks.md retornando lista de (completada, titulo, lineas_cuerpo)."""
    tasks_with_meta, _ = _parse_tasks_with_diagnostics(content)
    return [
        (is_done, title, [line for line, _ in body_entries])
        for is_done, title, body_entries in tasks_with_meta
    ]


def _strip_fence_delimiters(lines: list[str]) -> list[str]:
    """Elimina las lineas delimitadoras de apertura/cierre de cercas conservando su contenido."""
    filtered: list[str] = []
    active_fence: Optional[tuple[str, int]] = None
    for line in lines:
        if active_fence is not None:
            if _is_fence_close(line, active_fence[0], active_fence[1]):
                active_fence = None
                continue
            filtered.append(line)
            continue

        opened = _open_fence_marker(line)
        if opened is not None:
            active_fence = opened
            continue
        filtered.append(line)
    return filtered


def _has_valid_observed_proof(body_entries: list[tuple[str, bool]] | list[str]) -> bool:
    """Determina si el cuerpo de una tarea contiene evidencia de prueba observada valida."""
    entries: list[tuple[str, bool]] = [
        entry if isinstance(entry, tuple) else (entry, False)
        for entry in body_entries
    ]

    found_idx = -1
    for i, (line, in_fence) in enumerate(entries):
        if not in_fence and OBSERVED_PROOF_HEADER_PATTERN.match(line):
            found_idx = i
            break

    if found_idx == -1:
        return False

    proof_lines = [line for line, _ in entries[found_idx:]]
    first_line_rest = proof_lines[0].split(":", 1)[1] if ":" in proof_lines[0] else ""
    following_lines = _strip_fence_delimiters(proof_lines[1:])
    all_content = "\n".join([first_line_rest] + following_lines)
    cleaned = all_content.strip(" \t\r\n*:_`~")

    if not cleaned:
        return False

    if (
        "*(pendiente)*" in all_content.lower()
        or "*(pending)*" in all_content.lower()
        or "(pendiente)" in cleaned.lower()
        or "(pending)" in cleaned.lower()
    ):
        return False

    return True


def _iter_non_fenced_lines(content: str) -> list[str]:
    """Devuelve unicamente las lineas fuera de bloques de codigo cercados."""
    result: list[str] = []
    active_fence: Optional[tuple[str, int]] = None
    for line in content.splitlines():
        if active_fence is not None:
            if _is_fence_close(line, active_fence[0], active_fence[1]):
                active_fence = None
            continue
        opened = _open_fence_marker(line)
        if opened is not None:
            active_fence = opened
            continue
        result.append(line)
    return result


_ARCH = "docs/brain/architecture.md"
_CONFIG = ".compass/config.json"
_NPM = re.compile(r"npm(?: --prefix ([\w./-]+))? (?:test|run ([\w.:-]+))")


def _read_local(root: Path, name: str, warnings: list[CheckIssue]) -> Optional[str]:
    """Fuentes opcionales. No seguir enlaces externos ni leer dispositivos."""
    try:
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.exists():
            return None
        if path.is_file():
            return path.read_text(encoding="utf-8")
    except (OSError, RuntimeError, ValueError):
        pass
    warnings.append(CheckIssue("INVALID_PREPARATION_DATA", name, "No se pudo leer el archivo."))
    return None


def _read_json(root: Path, name: str, warnings: list[CheckIssue]) -> Optional[dict]:
    text = _read_local(root, name, warnings)
    if text is None:
        return None
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except (ValueError, RecursionError):
        pass
    warnings.append(CheckIssue("INVALID_PREPARATION_DATA", name, "Revisa el objeto JSON."))
    return None


def _check_npm(root: Path, value: str, scope: str, warnings: list[CheckIssue]) -> None:
    """Solo formas literales sencillas. No expandir variables ni evaluar shell."""
    parts = value.split(" && ")
    directory = "."
    change = re.fullmatch(r"cd ([\w./-]+)", parts[0])
    if change:
        directory = change[1]
        parts = parts[1:]
    for part in parts:
        match = _NPM.fullmatch(part)
        if not match:
            # Unknown shell fragments may change the working directory.
            break
        folder = Path(directory) / (match[1] or ".")
        if folder.is_absolute() or ".." in folder.parts:
            warnings.append(CheckIssue("NPM_PATH_UNCHECKED", _ARCH, "Revisa la ruta npm de " + scope))
            continue
        name = str(folder / "package.json")
        before = len(warnings)
        data = _read_json(root, name, warnings)
        if data is None:
            if len(warnings) == before:
                warnings.append(CheckIssue("NPM_MANIFEST_MISSING", name, "Falta el manifiesto local para " + scope))
            continue
        scripts = data.get("scripts")
        script = scripts.get(match[2] or "test") if isinstance(scripts, dict) else None
        if not isinstance(script, str) or not script.strip():
            warnings.append(CheckIssue("NPM_SCRIPT_MISSING", name, "Revisa el script npm de " + scope))


def _template_drift_warnings(root: Path, is_installed: bool) -> list[CheckIssue]:
    """Emite como maximo un aviso de deriva por ruta gestionada presente."""
    if not is_installed:
        return []
    config_data, config_status = read_config_dict(root)
    uses_fallback = (
        config_status != "ok"
        or config_data is None
        or project_config_from_dict(config_data) is None
    )
    if uses_fallback:
        arch_path = root / "docs" / "brain" / "architecture.md"
        arch_status, _ = inspect_local_file(root, "docs/brain/architecture.md")
        if (arch_path.exists() or arch_path.is_symlink()) and arch_status is not LocalFileStatus.OK:
            return []
    try:
        config = extract_project_config(root)
        bundle = render_project_bundle(config)
    except (FileNotFoundError, OSError, RuntimeError, TypeError, ValueError):
        return []
    managed_hashes = load_managed_hashes(root)
    messages = {
        TemplateStatus.OUTDATED: (
            "Plantilla desactualizada respecto al render actual. "
            "Recomendacion: ejecuta `compass update` para actualizarla."
        ),
        TemplateStatus.CUSTOMIZED: (
            "Contenido local personalizado; se conserva sin sobrescribir. "
            "Usa `compass update --apply --force` solo si quieres reemplazarlo."
        ),
        TemplateStatus.TRACKING_MISSING: (
            "Contenido distinto del render actual sin huella valida. "
            "Recomendacion: ejecuta `compass update --preview` para revisar el plan."
        ),
    }
    codes = {
        TemplateStatus.OUTDATED: "TEMPLATE_OUTDATED",
        TemplateStatus.CUSTOMIZED: "TEMPLATE_CUSTOMIZED",
        TemplateStatus.TRACKING_MISSING: "TEMPLATE_TRACKING_MISSING",
    }
    warnings: list[CheckIssue] = []
    for item in classify_managed_files(root, bundle, managed_hashes):
        if item.status in messages:
            warnings.append(
                CheckIssue(
                    code=codes[item.status],
                    path=item.path,
                    message=messages[item.status],
                )
            )
    return warnings


def _preparation(root: Path) -> tuple[bool, list[CheckIssue]]:
    """Contrasta las declaraciones sin atribuirles evidencia de ejecución."""
    warnings: list[CheckIssue] = []
    arch = _read_local(root, _ARCH, warnings) or ""
    config = _read_json(root, _CONFIG, warnings) or {}
    commands: dict[str, str] = {}
    labels = {label.lower(): (key, scope) for key, label, scope in PREPARATION_DECLARATIONS}
    pattern = re.compile(
        r"^\s*(?:[-*]\s+)?(?:\*\*|__)?(Unit & Integration Tests|Static / Lint Gate|"
        r"E2E / Browser UI Tests|Frontend Unit|Frontend Static|Extra Check)[^:]*:"
        r"(?:\*\*|__)?\s*(?:`([^`\n]+)`|([^`\n]+)$)", re.I
    )
    for line in _iter_non_fenced_lines(arch):
        match = pattern.match(line)
        if not match:
            continue
        label, value = match[1].lower(), (match[2] or match[3]).strip()
        if not value.strip("*_ "):
            continue
        key, scope = labels.get(label, ("", label))
        if key:
            commands[key] = value
        _check_npm(root, value, scope, warnings)

    for key, _, scope in PREPARATION_DECLARATIONS:
        if key not in config:
            continue
        saved = config[key]
        if not isinstance(saved, str) or not saved.strip():
            warnings.append(CheckIssue("INVALID_PREPARATION_DATA", _CONFIG, "Revisa el valor de " + scope))
        elif key in commands and saved.strip() != commands[key]:
            if saved.strip().upper() == commands[key].upper() == "N/A":
                continue
            warnings.append(CheckIssue("COMMAND_DRIFT", _ARCH, f"El comando de {scope} difiere de {_CONFIG}."))

    if (root / "package.json").is_file() and (
        commands.get("test_command") == "pytest" or commands.get("lint_command") == "ruff check"
    ):
        from .inspector import inspect_project

        if "python" not in inspect_project(root).detected_stacks and not any(
            (root / "backend" / name).is_file()
            for name in ("pyproject.toml", "requirements.txt", "setup.py")
        ):
            warnings.append(CheckIssue("CHECK_STACK_MISMATCH", _ARCH,
                                       "Proyecto Node sin señales de Python. Revisa pytest y Ruff."))
    return commands.get("e2e_command", "N/A").upper() != "N/A", warnings


def _extract_markdown_links_outside_fences(content: str) -> list[str]:
    """Extrae destinos de enlaces Markdown fuera de cercas de codigo y codigo inline."""
    targets: list[str] = []
    for line in _iter_non_fenced_lines(content):
        sanitized = INLINE_CODE_SPAN_PATTERN.sub("", line)
        targets.extend(MARKDOWN_LINK_PATTERN.findall(sanitized))
    return targets


def _validate_ops_sheet_format(rel_path: str, content: str) -> list[CheckIssue]:
    """Valida los campos minimos obligatorios de una ficha operativa."""
    body_low = "\n".join(_iter_non_fenced_lines(content)).lower()
    missing: list[str] = []

    if "entorno" not in body_low and "environment" not in body_low:
        missing.append("entorno/environment")
    if "fuente autorizada" not in body_low and "authorized source" not in body_low:
        missing.append("fuente autorizada/authorized source")
    if not any(
        tag in body_low
        for tag in ("ejemplo", "example", "declarado", "declared", "observado", "observed")
    ):
        missing.append("clasificacion (ejemplo/declarado/observado)")

    has_observation = any(
        marker in body_low
        for marker in (
            "hecho observado",
            "observado:",
            "observed:",
            "**observado**",
            "**observed**",
            "observed fact",
            "### observado",
            "### observed",
        )
    )
    if has_observation:
        if "fecha" not in body_low and "date" not in body_low:
            missing.append("fecha/date para hecho observado")
        if "vigencia" not in body_low and "ttl" not in body_low and "validity" not in body_low:
            missing.append("vigencia/ttl para hecho observado")

    if not missing:
        return []

    return [
        CheckIssue(
            code="INVALID_OPS_SHEET",
            path=rel_path,
            message=f"Ficha operativa incompleta; falta: {', '.join(missing)}.",
        )
    ]


def _scan_ops_secrets_and_paths(rel_path: str, content: str) -> list[CheckIssue]:
    """Escanea offline credenciales literales, claves privadas, tokens y rutas privadas."""
    reasons: list[str] = []
    if OPS_PRIVATE_KEY_PATTERN.search(content):
        reasons.append("bloque de clave privada")
    if OPS_KNOWN_TOKEN_PATTERN.search(content):
        reasons.append("token de servicio reconocible")
    if OPS_CREDENTIAL_PATTERN.search(content) or OPS_SECRET_ASSIGN_PATTERN.search(content):
        reasons.append("credencial literal sin placeholder logico")
    if OPS_PRIVATE_PATH_PATTERN.search(content):
        reasons.append("ruta privada de home de usuario")

    if not reasons:
        return []

    return [
        CheckIssue(
            code="OPS_SECRET_OR_PRIVATE_PATH",
            path=rel_path,
            message=f"Contenido sensible o no portable detectado ({', '.join(reasons)}). Usa referencias logicas (env:/secret:).",
        )
    ]


def _verify_operations_context(
    root_path: Path, index_content: Optional[str]
) -> tuple[bool, list[CheckIssue]]:
    """Valida de forma determinista y offline el contrato opcional docs/brain/operations/."""
    ops_dir = root_path / "docs" / "brain" / "operations"
    if not ops_dir.is_dir():
        return False, []

    ops_index = ops_dir / "index.md"
    ops_sheets = sorted(p for p in ops_dir.rglob("*.md") if p != ops_index)
    if not ops_index.is_file() and not ops_sheets:
        return False, []

    issues: list[CheckIssue] = []

    # 1. Aislamiento O(1) en docs/brain/index.md
    if index_content is not None:
        ops_lines = [line for line in index_content.splitlines() if "operations/" in line]
        if len(ops_lines) > 1:
            issues.append(
                CheckIssue(
                    code="OPS_INDEX_BLOAT",
                    path="docs/brain/index.md",
                    message=(
                        f"docs/brain/index.md contiene {len(ops_lines)} referencias a operations/; "
                        "debe mantener aislamiento O(1) enlazando unicamente a operations/index.md."
                    ),
                )
            )
        elif "operations/index.md" not in index_content:
            issues.append(
                CheckIssue(
                    code="OPS_INDEX_UNLINKED",
                    path="docs/brain/index.md",
                    message="docs/brain/index.md debe enlazar al sub-indice operations/index.md.",
                )
            )

    # 2. Validacion de docs/brain/operations/index.md (presupuesto y enlaces)
    files_to_scan: list[Path] = []
    if not ops_index.is_file():
        issues.append(
            CheckIssue(
                code="OPS_INDEX_UNLINKED",
                path="docs/brain/operations/index.md",
                message="Existen fichas en docs/brain/operations/ pero falta docs/brain/operations/index.md.",
            )
        )
    else:
        files_to_scan.append(ops_index)
        ops_index_content = ops_index.read_text(encoding="utf-8")
        ops_index_lines = ops_index_content.splitlines()
        if len(ops_index_lines) > OPERATIONS_INDEX_MAX_LINES:
            issues.append(
                CheckIssue(
                    code="BUDGET_EXCEEDED",
                    path="docs/brain/operations/index.md",
                    message=(
                        f"docs/brain/operations/index.md excede el presupuesto maximo de "
                        f"{OPERATIONS_INDEX_MAX_LINES} lineas ({len(ops_index_lines)} lineas)."
                    ),
                )
            )

        for raw_target in _extract_markdown_links_outside_fences(ops_index_content):
            stripped = raw_target.strip()
            if not stripped:
                continue
            target_token = stripped.split()[0].strip("<>")
            low_target = target_token.lower()
            if (
                low_target.startswith("http://")
                or low_target.startswith("https://")
                or low_target.startswith("mailto:")
                or target_token.startswith("#")
            ):
                continue
            clean_target = target_token.split("#", 1)[0].split("?", 1)[0].strip()
            if clean_target.lower().endswith(".md"):
                resolved = (ops_index.parent / clean_target).resolve()
                if not resolved.is_file():
                    issues.append(
                        CheckIssue(
                            code="BROKEN_OPS_LINK",
                            path="docs/brain/operations/index.md",
                            message=f"Enlace operativo roto en operations/index.md: '{clean_target}' no existe.",
                        )
                    )

    # 3. Validacion de formato de fichas operativas
    for sheet in ops_sheets:
        files_to_scan.append(sheet)
        rel_sheet = sheet.relative_to(root_path).as_posix()
        sheet_content = sheet.read_text(encoding="utf-8")
        issues.extend(_validate_ops_sheet_format(rel_sheet, sheet_content))

    # 4. Escaneo offline de secretos y rutas privadas
    for doc_path in files_to_scan:
        rel_doc = doc_path.relative_to(root_path).as_posix()
        doc_content = doc_path.read_text(encoding="utf-8")
        issues.extend(_scan_ops_secrets_and_paths(rel_doc, doc_content))

    return True, issues


def verify_harness(root: Path) -> HarnessReport:
    """Audita de forma determinista el estado e invariantes del arnes en el proyecto."""
    root_path = Path(root).resolve()
    issues: list[CheckIssue] = []

    # 1. Inspeccion de archivos del Cerebro
    present_brain: list[str] = []
    missing_brain: list[str] = []
    for file_rel in REQUIRED_BRAIN_FILES:
        target = root_path / file_rel
        if target.is_file():
            present_brain.append(file_rel)
        else:
            missing_brain.append(file_rel)
            issues.append(
                CheckIssue(
                    code="MISSING_BRAIN_FILE",
                    path=file_rel,
                    message=f"Archivo obligatorio del cerebro ausente: {file_rel}",
                )
            )

    is_installed = (root_path / "AGENTS.md").is_file() or (root_path / "docs/brain/index.md").is_file()

    # 2. Presupuesto de contexto
    agents_file = root_path / "AGENTS.md"
    if agents_file.is_file():
        agents_text = read_local_text(root_path, "AGENTS.md")
        agents_lines = agents_text.splitlines() if agents_text is not None else []
        if len(agents_lines) > AGENTS_MAX_LINES:
            issues.append(
                CheckIssue(
                    code="BUDGET_EXCEEDED",
                    path="AGENTS.md",
                    message=f"AGENTS.md excede el presupuesto maximo de {AGENTS_MAX_LINES} lineas ({len(agents_lines)} lineas).",
                )
            )

    handoff_file = root_path / "docs/brain/handoff.md"
    if handoff_file.is_file():
        handoff_lines = handoff_file.read_text(encoding="utf-8").splitlines()
        if len(handoff_lines) > HANDOFF_MAX_LINES:
            issues.append(
                CheckIssue(
                    code="BUDGET_EXCEEDED",
                    path="docs/brain/handoff.md",
                    message=f"docs/brain/handoff.md excede el presupuesto maximo de {HANDOFF_MAX_LINES} lineas ({len(handoff_lines)} lineas).",
                )
            )

    # 2.1 Presupuesto y validez del contrato de diseno UI (docs/brain/design.md) y Agent Eyes
    design_file = root_path / "docs/brain/design.md"
    has_design_contract = False
    if design_file.is_file():
        has_design_contract = True
        design_lines = design_file.read_text(encoding="utf-8").splitlines()
        if len(design_lines) > DESIGN_MAX_LINES:
            issues.append(
                CheckIssue(
                    code="BUDGET_EXCEEDED",
                    path="docs/brain/design.md",
                    message=f"docs/brain/design.md excede el presupuesto maximo de {DESIGN_MAX_LINES} lineas ({len(design_lines)} lineas).",
                )
            )
        content_lower = "\n".join(design_lines).lower()
        has_tokens = "token" in content_lower or "paleta" in content_lower
        has_typography = "typograph" in content_lower or "tipograf" in content_lower
        if not (has_tokens and has_typography):
            issues.append(
                CheckIssue(
                    code="INCOMPLETE_DESIGN_CONTRACT",
                    path="docs/brain/design.md",
                    message="docs/brain/design.md esta incompleto: debe incluir secciones de Design Tokens y Typography.",
                )
            )

    has_agent_eyes, warnings = _preparation(root_path)
    warnings.extend(_template_drift_warnings(root_path, is_installed))

    # 3. Aislamiento O(1) de decisiones tecnicas en docs/brain/index.md
    index_file = root_path / "docs/brain/index.md"
    index_content: Optional[str] = None
    if index_file.is_file():
        index_content = index_file.read_text(encoding="utf-8")
        index_lines = index_content.splitlines()
        decision_lines = [line for line in index_lines if "decisions/" in line]
        if "decisions/index.md" not in index_content:
            issues.append(
                CheckIssue(
                    code="ADR_INDEX_BLOAT",
                    path="docs/brain/index.md",
                    message="docs/brain/index.md debe enlazar al sub-indice decisions/index.md.",
                )
            )
        elif len(decision_lines) > 1:
            issues.append(
                CheckIssue(
                    code="ADR_INDEX_BLOAT",
                    path="docs/brain/index.md",
                    message=(
                        f"docs/brain/index.md contiene {len(decision_lines)} referencias a decisions/; "
                        "debe mantener aislamiento O(1) enlazando unicamente a decisions/index.md."
                    ),
                )
            )

    # 3.1 Contexto operativo bajo demanda (docs/brain/operations/)
    has_operations_context, ops_issues = _verify_operations_context(root_path, index_content)
    issues.extend(ops_issues)

    # 4. Inspeccion de Skills y Enlaces Simbolicos
    installed_skills: list[str] = []
    compass_skills_dir = root_path / ".compass" / "skills"
    if compass_skills_dir.is_dir():
        for item in sorted(compass_skills_dir.iterdir()):
            if item.is_dir() and (item / "SKILL.md").is_file():
                installed_skills.append(item.name)

    active_symlinks: list[str] = []
    broken_symlinks: list[str] = []
    for assistant_rel in ASSISTANT_SKILL_DIRS:
        assistant_dir = root_path / assistant_rel
        if assistant_dir.is_dir():
            for entry in sorted(assistant_dir.iterdir()):
                if entry.is_symlink():
                    rel_path = f"{assistant_rel}/{entry.name}"
                    if not entry.exists():
                        broken_symlinks.append(rel_path)
                        issues.append(
                            CheckIssue(
                                code="BROKEN_SYMLINK",
                                path=rel_path,
                                message=f"Enlace simbolico roto: {rel_path} apunta a un destino inexistente.",
                            )
                        )
                    else:
                        active_symlinks.append(rel_path)

    # 5. Auditoria de specs/*/tasks.md
    specs_progress: list[SpecProgress] = []
    specs_dir = root_path / "specs"
    if specs_dir.is_dir():
        for spec_dir in sorted(specs_dir.iterdir()):
            if spec_dir.is_dir():
                spec_id = spec_dir.name
                has_spec_md = (spec_dir / "spec.md").is_file()
                has_plan_md = (spec_dir / "plan.md").is_file()
                tasks_file = spec_dir / "tasks.md"
                has_tasks_md = tasks_file.is_file()

                total_tasks = 0
                completed_tasks = 0
                tasks_missing_proof: list[str] = []

                if has_tasks_md:
                    tasks_content = tasks_file.read_text(encoding="utf-8")
                    parsed_tasks, unparsed_markers = _parse_tasks_with_diagnostics(tasks_content)
                    total_tasks = len(parsed_tasks)

                    for line_no, raw_line in unparsed_markers:
                        issues.append(
                            CheckIssue(
                                code="UNPARSED_TASK_MARKER",
                                path=f"specs/{spec_id}/tasks.md",
                                message=(
                                    f"Linea {line_no}: marca de cierre de tarea no reconocida ('{raw_line}'). "
                                    "Usa '- [x] Titulo de tarea' o '### [x] Titulo de tarea'."
                                ),
                            )
                        )

                    for is_done, title, body_entries in parsed_tasks:
                        if is_done:
                            completed_tasks += 1
                            if not _has_valid_observed_proof(body_entries):
                                tasks_missing_proof.append(title)
                                issues.append(
                                    CheckIssue(
                                        code="MISSING_OBSERVED_PROOF",
                                        path=f"specs/{spec_id}/tasks.md",
                                        message=f"Tarea completada sin evidencia de Prueba Observada: {title}",
                                    )
                                )

                if not (has_spec_md or has_plan_md or has_tasks_md):
                    continue

                specs_progress.append(
                    SpecProgress(
                        spec_id=spec_id,
                        has_spec_md=has_spec_md,
                        has_plan_md=has_plan_md,
                        has_tasks_md=has_tasks_md,
                        total_tasks=total_tasks,
                        completed_tasks=completed_tasks,
                        tasks_missing_proof=tuple(tasks_missing_proof),
                    )
                )

    return HarnessReport(
        is_installed=is_installed,
        present_brain_files=tuple(present_brain),
        missing_brain_files=tuple(missing_brain),
        installed_skills=tuple(installed_skills),
        active_symlinks=tuple(active_symlinks),
        broken_symlinks=tuple(broken_symlinks),
        specs_progress=tuple(specs_progress),
        issues=tuple(issues),
        has_design_contract=has_design_contract,
        has_agent_eyes=has_agent_eyes,
        has_operations_context=has_operations_context,
        warnings=tuple(warnings),
    )
