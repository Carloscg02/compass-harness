"""Estado compartido de configuracion y huellas de plantillas gestionadas."""

from dataclasses import dataclass
from enum import Enum
import errno
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Mapping, Optional

from compass_harness.core.renderer import ProjectConfig

CONFIG_RELATIVE_PATH = ".compass/config.json"
HEX_DIGEST_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_MANAGED_SKILL_PATH_PATTERN = re.compile(r"^\.compass/skills/[^/]+/SKILL\.md$")


class LocalFileStatus(str, Enum):
    """Estado seguro de una ruta local antes de leer o escribir."""

    OK = "ok"
    MISSING = "missing"
    UNREADABLE = "unreadable"
    UNSAFE = "unsafe"


class UnsafePathError(ValueError):
    """Ruta local rechazada por escapar de la raiz o atravesar un symlink."""


def normalize_newlines(text: str) -> str:
    """Normaliza saltos de linea sin recortar espacios."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def content_hash(text: str) -> str:
    """Calcula el SHA-256 del texto UTF-8 con normalizacion de saltos de linea."""
    return hashlib.sha256(normalize_newlines(text).encode("utf-8")).hexdigest()


def is_valid_digest(value: object) -> bool:
    """Indica si el valor es un digest SHA-256 hexadecimal minusculo valido."""
    return isinstance(value, str) and bool(HEX_DIGEST_PATTERN.fullmatch(value))


def _safe_relative_parts(rel_path: str) -> Optional[tuple[str, ...]]:
    """Valida que la ruta relativa no sea absoluta ni contenga travesia '..'."""
    rel = Path(rel_path)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        return None
    return rel.parts


def _path_has_symlink_component(target_root: Path, rel_path: str) -> bool:
    """Detecta un symlink en la ruta final o en cualquiera de sus padres."""
    parts = _safe_relative_parts(rel_path)
    if parts is None:
        return True
    current = target_root
    try:
        for part in parts:
            current = current / part
            if current.is_symlink():
                return True
    except (OSError, RuntimeError, ValueError):
        return True
    return False


def inspect_local_file(root: Path, rel_path: str) -> tuple[LocalFileStatus, Optional[str]]:
    """Decide si una ruta local esta ausente, es insegura, ilegible o texto UTF-8 seguro."""
    target_root = Path(root).resolve()
    if _path_has_symlink_component(target_root, rel_path):
        return LocalFileStatus.UNSAFE, None
    parts = _safe_relative_parts(rel_path)
    if parts is None:
        return LocalFileStatus.UNSAFE, None
    path = target_root.joinpath(*parts)
    try:
        resolved = path.resolve()
        if not resolved.is_relative_to(target_root):
            return LocalFileStatus.UNSAFE, None
        if not path.exists():
            return LocalFileStatus.MISSING, None
        if not path.is_file():
            return LocalFileStatus.UNREADABLE, None
        return LocalFileStatus.OK, normalize_newlines(path.read_bytes().decode("utf-8"))
    except (OSError, RuntimeError, ValueError):
        return LocalFileStatus.UNREADABLE, None


def read_local_text(root: Path, rel_path: str) -> Optional[str]:
    """Lee UTF-8 local sin seguir enlaces fuera de la raiz ni exponer valores."""
    status, text = inspect_local_file(root, rel_path)
    return text if status is LocalFileStatus.OK else None


def ensure_safe_write_path(root: Path, rel_path: str) -> Path:
    """Devuelve la ruta destino solo si no es symlink ni escapa de la raiz."""
    target_root = Path(root).resolve()
    parts = _safe_relative_parts(rel_path)
    if parts is None or _path_has_symlink_component(target_root, rel_path):
        raise UnsafePathError(f"Ruta local no segura: {rel_path}")
    path = target_root.joinpath(*parts)
    try:
        if not path.resolve().is_relative_to(target_root):
            raise UnsafePathError(f"Ruta local fuera de la raiz: {rel_path}")
    except (OSError, RuntimeError, ValueError) as exc:
        raise UnsafePathError(f"Ruta local no resoluble: {rel_path}") from exc
    return path


def safe_write_bytes(root: Path, rel_path: str, data: bytes) -> None:
    """Escribe bytes sin atravesar symlinks y revalidando los padres tras crear directorios."""
    target_root = Path(root).resolve()
    target = ensure_safe_write_path(target_root, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target = ensure_safe_write_path(target_root, rel_path)
    if target.is_symlink():
        raise UnsafePathError(f"Destino symlink rechazado: {rel_path}")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(target, flags, 0o666)
    except OSError as exc:
        if target.is_symlink() or exc.errno == errno.ELOOP:
            raise UnsafePathError(f"Destino symlink rechazado: {rel_path}") from exc
        raise
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def safe_write_text(root: Path, rel_path: str, content: str) -> None:
    """Escribe texto UTF-8 mediante la guarda segura compartida."""
    safe_write_bytes(root, rel_path, content.encode("utf-8"))


def managed_bundle_paths(bundle: Mapping[str, str]) -> tuple[str, ...]:
    """Enumera las seis rutas gestionadas actuales del bundle renderizado."""
    paths = [
        path
        for path in bundle
        if path == "AGENTS.md" or _MANAGED_SKILL_PATH_PATTERN.fullmatch(path)
    ]
    return tuple(sorted(paths))


def parse_managed_hashes(raw_value: object) -> dict[str, str]:
    """Extrae solo entradas con ruta textual y digest valido; el resto carece de referencia."""
    if not isinstance(raw_value, dict):
        return {}
    result: dict[str, str] = {}
    for path, digest in raw_value.items():
        if isinstance(path, str) and is_valid_digest(digest):
            result[path] = digest
    return result


def read_config_dict(root: Path) -> tuple[Optional[dict[str, object]], str]:
    """Lee .compass/config.json acotado a la raiz. Estado: ok, missing o invalid."""
    target_root = Path(root).resolve()
    config_path = target_root / CONFIG_RELATIVE_PATH
    try:
        resolved = config_path.resolve()
        if not resolved.is_relative_to(target_root):
            return None, "missing"
        if not config_path.exists():
            return None, "missing"
        if not config_path.is_file():
            return None, "invalid"
        raw = config_path.read_bytes().decode("utf-8")
    except (OSError, RuntimeError, ValueError):
        return None, "invalid"
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None, "invalid"
    if not isinstance(data, dict):
        return None, "invalid"
    return data, "ok"


def load_managed_hashes(root: Path) -> dict[str, str]:
    """Carga las huellas validas persistidas, sin emitir avisos ni recorrer rutas."""
    data, status = read_config_dict(root)
    if status != "ok" or data is None:
        return {}
    return parse_managed_hashes(data.get("managed_file_hashes"))


def project_config_from_dict(data: object) -> Optional[ProjectConfig]:
    """Construye ProjectConfig desde un dict valido; devuelve None si esta incompleto."""
    if not isinstance(data, dict):
        return None
    try:
        project_name = data["project_name"]
        project_goal = data["project_goal"]
        tech_stack = data["tech_stack"]
        domain = data.get("domain", "General Software Engineering")
        architecture_style = data.get("architecture_style", "hexagonal")
        model_strategy = data.get("model_strategy", "subagent-fast")
        raw_assistants = data.get("target_assistants", ["antigravity"])
        test_command = data.get("test_command", "pytest")
        lint_command = data.get("lint_command", "ruff check")
        e2e_command = data.get("e2e_command", "N/A")
        text_fields = (
            project_name,
            project_goal,
            tech_stack,
            domain,
            architecture_style,
            model_strategy,
            test_command,
            lint_command,
            e2e_command,
        )
        if not all(isinstance(value, str) for value in text_fields):
            raise ValueError("Campos de configuracion textuales invalidos")
        if isinstance(raw_assistants, (list, tuple)):
            target_assistants = tuple(str(assistant) for assistant in raw_assistants)
        elif isinstance(raw_assistants, str):
            target_assistants = (raw_assistants,)
        else:
            raise ValueError("Asistentes objetivo invalidos")
        return ProjectConfig(
            project_name=project_name,
            project_goal=project_goal,
            tech_stack=tech_stack,
            domain=domain,
            architecture_style=architecture_style,
            model_strategy=model_strategy,
            target_assistants=target_assistants,
            test_command=test_command,
            lint_command=lint_command,
            e2e_command=e2e_command,
        )
    except (KeyError, TypeError, ValueError):
        return None


def extract_project_config(root: Path) -> ProjectConfig:
    """Extrae o reconstruye la configuracion del proyecto analizando disco o config.json."""
    target_root = Path(root).resolve()

    # 1. Si existe .compass/config.json valido, lo leemos directamente
    data, status = read_config_dict(target_root)
    if status == "ok" and data is not None:
        parsed = project_config_from_dict(data)
        if parsed is not None:
            return parsed

    agents_text = read_local_text(target_root, "AGENTS.md")
    brain_index_text = read_local_text(target_root, "docs/brain/index.md")

    if agents_text is None or brain_index_text is None:
        raise FileNotFoundError(
            f"El directorio '{target_root}' no esta inicializado con Compass "
            "(falta AGENTS.md o docs/brain/index.md)."
        )

    # 2. Reconstruccion desde docs/brain/index.md
    name_match = re.search(
        r"-\s+\*\*Nombre(?: del Paquete / Repo)?\*\*:\s*`?([^`\n]+)`?",
        brain_index_text,
    )
    if not name_match:
        name_match = re.search(r"#\s+Cerebro del Proyecto:\s*`?([^`\n]+)`?", brain_index_text)
    project_name = name_match.group(1).strip() if name_match else target_root.name

    goal_match = re.search(r"-\s+\*\*(?:Objetivo|Qué es|Que es)\*\*:\s*(.+)", brain_index_text)
    project_goal = (
        goal_match.group(1).strip()
        if goal_match
        else "Desarrollo asistido por agentes con Compass"
    )

    stack_match = re.search(
        r"-\s+\*\*Stack(?: Tecnologico)?\*\*:\s*`?([^`\n]+)`?",
        brain_index_text,
    )
    tech_stack = stack_match.group(1).strip() if stack_match else "python"

    domain_match = re.search(r"-\s+\*\*Dominio\*\*:\s*(.+)", brain_index_text)
    domain = domain_match.group(1).strip() if domain_match else "General Software Engineering"

    # 3. Reconstruccion desde docs/brain/architecture.md
    arch_text = read_local_text(target_root, "docs/brain/architecture.md")
    arch_style = "hexagonal"
    test_cmd = "pytest"
    lint_cmd = "ruff check"
    e2e_cmd = "N/A"

    if arch_text is not None:
        arch_lower = arch_text.lower()
        if "hexagonal" in arch_lower:
            arch_style = "hexagonal"
        elif "layered" in arch_lower or "en capas" in arch_lower:
            arch_style = "layered"
        elif "mvc" in arch_lower:
            arch_style = "mvc"
        elif "script" in arch_lower:
            arch_style = "script"

        test_match = re.search(
            r"-\s+\*\*Unit & Integration Tests.*?\*\*:\s*`?([^`\n]+)`?",
            arch_text,
        )
        if test_match:
            test_cmd = test_match.group(1).strip()

        lint_match = re.search(
            r"-\s+\*\*Static / Lint Gate.*?\*\*:\s*`?([^`\n]+)`?",
            arch_text,
        )
        if lint_match:
            lint_cmd = lint_match.group(1).strip()

        e2e_match = re.search(
            r"-\s+\*\*E2E / Browser UI Tests.*?\*\*:\s*`?([^`\n]+)`?",
            arch_text,
        )
        if e2e_match:
            e2e_cmd = e2e_match.group(1).strip()

    # 4. Estrategia de modelos desde AGENTS.md
    if "subagent-fast" in agents_text:
        model_strategy = "subagent-fast"
    elif "subagent-inherit" in agents_text:
        model_strategy = "subagent-inherit"
    elif "single" in agents_text:
        model_strategy = "single"
    else:
        model_strategy = "subagent-fast"

    # 5. Deteccion de asistentes desde directorios y archivos activos
    detected_assistants: list[str] = []
    if (target_root / ".agents").exists():
        detected_assistants.append("antigravity")
    if (target_root / ".claude").exists() or (target_root / "CLAUDE.md").exists():
        detected_assistants.append("claude")
    if (target_root / ".cursor").exists():
        detected_assistants.append("cursor")

    if not detected_assistants:
        detected_assistants = ["antigravity"]

    return ProjectConfig(
        project_name=project_name,
        project_goal=project_goal,
        tech_stack=tech_stack,
        domain=domain,
        architecture_style=arch_style,
        model_strategy=model_strategy,
        target_assistants=tuple(detected_assistants),
        test_command=test_cmd,
        lint_command=lint_cmd,
        e2e_command=e2e_cmd,
    )


def _safe_config_path(root: Path) -> Optional[Path]:
    """Valida que .compass y config.json no escapen de la raiz ni sean symlinks."""
    target_root = Path(root).resolve()
    compass_dir = target_root / ".compass"
    config_file = compass_dir / "config.json"
    try:
        if compass_dir.is_symlink():
            return None
        if not compass_dir.resolve().is_relative_to(target_root):
            return None
        if not config_file.resolve().is_relative_to(target_root):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    return config_file


def persist_project_config(
    root: Path,
    config: ProjectConfig,
    managed_file_hashes: Optional[Mapping[str, str]] = None,
) -> tuple[Path, bool]:
    """Persiste configuracion preservando claves adicionales; solo escribe si cambia."""
    target_root = Path(root).resolve()
    config_file = target_root / CONFIG_RELATIVE_PATH
    if _safe_config_path(target_root) is None:
        return config_file, False

    existing_data, status = read_config_dict(target_root)
    data: dict[str, object] = (
        dict(existing_data) if status == "ok" and existing_data is not None else {}
    )
    data.update(
        {
            "project_name": config.project_name,
            "project_goal": config.project_goal,
            "tech_stack": config.tech_stack,
            "domain": config.domain,
            "architecture_style": config.architecture_style,
            "model_strategy": config.model_strategy,
            "target_assistants": list(config.target_assistants),
            "test_command": config.test_command,
            "lint_command": config.lint_command,
            "e2e_command": config.e2e_command,
        }
    )

    if managed_file_hashes is not None:
        data["managed_file_hashes"] = {
            path: managed_file_hashes[path]
            for path in sorted(managed_file_hashes)
            if is_valid_digest(managed_file_hashes[path])
        }

    serialized = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    encoded = serialized.encode("utf-8")

    compass_dir = target_root / ".compass"
    try:
        compass_dir.mkdir(parents=True, exist_ok=True)
    except (OSError, RuntimeError):
        return config_file, False

    if _safe_config_path(target_root) is None:
        return config_file, False

    if config_file.is_symlink():
        try:
            config_file.unlink()
        except OSError:
            return config_file, False

    try:
        safe_config = ensure_safe_write_path(target_root, CONFIG_RELATIVE_PATH)
    except UnsafePathError:
        return config_file, False

    if safe_config.is_file():
        try:
            if safe_config.read_bytes() == encoded:
                return safe_config, False
        except OSError:
            pass

    try:
        safe_write_bytes(target_root, CONFIG_RELATIVE_PATH, encoded)
    except UnsafePathError:
        return config_file, False
    return safe_config, True


def save_project_config(
    root: Path,
    config: ProjectConfig,
    managed_file_hashes: Optional[Mapping[str, str]] = None,
) -> Path:
    """Guarda la configuracion actual del proyecto en .compass/config.json."""
    config_file, _ = persist_project_config(root, config, managed_file_hashes)
    return config_file


class TemplateStatus(str, Enum):
    """Clasificacion pura de un archivo gestionado frente al render actual."""

    CURRENT = "current"
    OUTDATED = "outdated"
    CUSTOMIZED = "customized"
    TRACKING_MISSING = "tracking_missing"
    MISSING = "missing"
    UNSAFE = "unsafe"


@dataclass(frozen=True)
class ManagedFileStatus:
    """Estado clasificado de una ruta gestionada presente o ausente en disco."""

    path: str
    status: TemplateStatus


def classify_managed_files(
    root: Path,
    bundle: Mapping[str, str],
    managed_hashes: Mapping[str, str],
) -> tuple[ManagedFileStatus, ...]:
    """Aplica la precedencia pura de CA-6 en orden estable de rutas."""
    target_root = Path(root).resolve()
    statuses: list[ManagedFileStatus] = []
    for path in managed_bundle_paths(bundle):
        file_status, disk_text = inspect_local_file(target_root, path)
        if file_status is LocalFileStatus.UNSAFE:
            statuses.append(ManagedFileStatus(path=path, status=TemplateStatus.UNSAFE))
            continue
        if file_status is LocalFileStatus.MISSING:
            statuses.append(ManagedFileStatus(path=path, status=TemplateStatus.MISSING))
            continue
        if file_status is LocalFileStatus.UNREADABLE or disk_text is None:
            previous = managed_hashes.get(path)
            status = (
                TemplateStatus.CUSTOMIZED
                if is_valid_digest(previous)
                else TemplateStatus.TRACKING_MISSING
            )
            statuses.append(ManagedFileStatus(path=path, status=status))
            continue
        disk_digest = content_hash(disk_text)
        render_digest = content_hash(bundle[path])
        if disk_digest == render_digest:
            status = TemplateStatus.CURRENT
        else:
            previous = managed_hashes.get(path)
            if is_valid_digest(previous):
                if disk_digest == previous:
                    status = TemplateStatus.OUTDATED
                else:
                    status = TemplateStatus.CUSTOMIZED
            else:
                status = TemplateStatus.TRACKING_MISSING
        statuses.append(ManagedFileStatus(path=path, status=status))
    return tuple(statuses)



