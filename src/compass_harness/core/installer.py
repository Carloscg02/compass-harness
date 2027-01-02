"""Motor de instalacion y onboarding de compass-harness."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil

from compass_harness.core.config_state import (
    LocalFileStatus,
    UnsafePathError,
    content_hash,
    inspect_local_file,
    load_managed_hashes,
    managed_bundle_paths,
    persist_project_config,
    safe_write_text,
)
from compass_harness.core.renderer import ProjectConfig, render_project_bundle

ASSISTANT_SKILL_DIRS: dict[str, str] = {
    "antigravity": ".agents/skills",
    "codex": ".agents/skills",
    "claude": ".claude/skills",
    "cursor": ".cursor/skills",
}

SKILL_NAMES: tuple[str, ...] = (
    "tdd",
    "project-architect",
    "sdd-workflow",
    "mentor-guide",
    "ui-design",
)

DIRECTORIES_TO_ENSURE: tuple[str, ...] = (
    "docs/brain/modules",
    "specs",
    "guides",
)


@dataclass(frozen=True)
class SymlinkSpec:
    """Especificacion de un enlace simbolico relativo para una skill."""

    link_path: str
    target_path: str


@dataclass(frozen=True)
class InstallationPlan:
    """Plan determinista de instalacion sin efectos secundarios."""

    config: ProjectConfig
    files_to_create: tuple[str, ...]
    existing_conflicts: tuple[str, ...]
    symlinks_to_create: tuple[SymlinkSpec, ...]
    directories_to_ensure: tuple[str, ...] = DIRECTORIES_TO_ENSURE


@dataclass(frozen=True)
class InstallationResult:
    """Resultado tras la aplicacion de la instalacion en disco."""

    written_files: tuple[str, ...]
    skipped_files: tuple[str, ...]
    created_symlinks: tuple[str, ...]
    ensured_directories: tuple[str, ...] = DIRECTORIES_TO_ENSURE
    config_saved: bool = False


def render_claude_md(config: ProjectConfig) -> str:
    """Renderiza el archivo puente CLAUDE.md referenciando AGENTS.md."""
    return f"""# Claude Guide: {config.project_name}

Este proyecto utiliza el Meta-Harness Compass.
Para instrucciones de desarrollo, flujos de trabajo y memoria del proyecto, consulta:
- `AGENTS.md`
- `docs/brain/index.md`
"""


def _get_bundle_files(config: ProjectConfig) -> dict[str, str]:
    bundle = render_project_bundle(config)
    if "claude" in config.target_assistants:
        bundle["CLAUDE.md"] = render_claude_md(config)
    return bundle


def _compute_symlinks(target_assistants: tuple[str, ...]) -> tuple[SymlinkSpec, ...]:
    skill_dirs: list[str] = []
    for assistant in target_assistants:
        normalized = assistant.strip().lower()
        if normalized in ASSISTANT_SKILL_DIRS:
            directory = ASSISTANT_SKILL_DIRS[normalized]
            if directory not in skill_dirs:
                skill_dirs.append(directory)

    symlinks: list[SymlinkSpec] = []
    for directory in skill_dirs:
        for skill in SKILL_NAMES:
            symlinks.append(
                SymlinkSpec(
                    link_path=f"{directory}/{skill}",
                    target_path=f".compass/skills/{skill}",
                )
            )
    return tuple(symlinks)


def plan_installation(root: Path, config: ProjectConfig) -> InstallationPlan:
    """Calcula el plan de instalacion sin modificar el sistema de archivos."""
    target_root = root.resolve()
    bundle = _get_bundle_files(config)

    files_to_create: list[str] = []
    existing_conflicts: list[str] = []

    for rel_path in bundle:
        file_status, _ = inspect_local_file(target_root, rel_path)
        if file_status is LocalFileStatus.MISSING:
            files_to_create.append(rel_path)
        else:
            existing_conflicts.append(rel_path)

    symlinks = _compute_symlinks(config.target_assistants)

    return InstallationPlan(
        config=config,
        files_to_create=tuple(files_to_create),
        existing_conflicts=tuple(existing_conflicts),
        symlinks_to_create=symlinks,
        directories_to_ensure=DIRECTORIES_TO_ENSURE,
    )


def _symlink_needs_repair(root: Path, symlink: SymlinkSpec, force: bool = False) -> bool:
    """Determina si un enlace relativo falta o apunta a un destino distinto."""
    target_root = root.resolve()
    link_abs = target_root / symlink.link_path
    target_abs = target_root / symlink.target_path
    relative_target = os.path.relpath(target_abs, link_abs.parent)
    if link_abs.is_symlink():
        return os.readlink(link_abs) != relative_target
    if link_abs.exists():
        return force
    return True


def _apply_symlinks(
    root: Path, symlinks: tuple[SymlinkSpec, ...], force: bool = False
) -> tuple[str, ...]:
    """Crea o repara solo enlaces ausentes o incorrectos, sin tocar los correctos."""
    target_root = root.resolve()
    created_symlinks: list[str] = []
    for symlink in symlinks:
        if not _symlink_needs_repair(target_root, symlink, force=force):
            continue
        link_abs = target_root / symlink.link_path
        target_abs = target_root / symlink.target_path
        link_abs.parent.mkdir(parents=True, exist_ok=True)
        relative_target = os.path.relpath(target_abs, link_abs.parent)

        if link_abs.is_symlink():
            link_abs.unlink()
        elif link_abs.exists():
            if not force:
                continue
            if link_abs.is_dir():
                shutil.rmtree(link_abs)
            else:
                link_abs.unlink()

        try:
            link_abs.symlink_to(relative_target, target_is_directory=True)
            created_symlinks.append(symlink.link_path)
        except OSError:
            if target_abs.is_dir():
                shutil.copytree(target_abs, link_abs, dirs_exist_ok=True)
            created_symlinks.append(symlink.link_path)
    return tuple(created_symlinks)


def apply_installation(
    root: Path, config: ProjectConfig, force: bool = False
) -> InstallationResult:
    """Aplica la instalacion en disco, creando archivos, directorios y symlinks."""
    target_root = root.resolve()
    plan = plan_installation(target_root, config)

    ensured_dirs: list[str] = []
    for directory in plan.directories_to_ensure:
        dir_path = target_root / directory
        dir_path.mkdir(parents=True, exist_ok=True)
        ensured_dirs.append(directory)

    bundle = _get_bundle_files(config)
    managed_paths = set(managed_bundle_paths(bundle))
    previous_hashes = load_managed_hashes(target_root)
    updated_hashes = {
        path: digest
        for path, digest in previous_hashes.items()
        if path in managed_paths
    }
    written_files: list[str] = []
    skipped_files: list[str] = []

    for rel_path, content in bundle.items():
        file_status, disk_text = inspect_local_file(target_root, rel_path)
        if file_status is LocalFileStatus.UNSAFE:
            skipped_files.append(rel_path)
            continue
        if file_status is not LocalFileStatus.MISSING and not force:
            skipped_files.append(rel_path)
            if rel_path in managed_paths and file_status is LocalFileStatus.OK:
                render_digest = content_hash(content)
                if disk_text is not None and content_hash(disk_text) == render_digest:
                    updated_hashes[rel_path] = render_digest
            continue
        try:
            safe_write_text(target_root, rel_path, content)
        except UnsafePathError:
            skipped_files.append(rel_path)
            continue
        written_files.append(rel_path)
        if rel_path in managed_paths:
            updated_hashes[rel_path] = content_hash(content)

    created_symlinks = _apply_symlinks(target_root, plan.symlinks_to_create, force=force)
    _, config_saved = persist_project_config(target_root, config, updated_hashes)

    return InstallationResult(
        written_files=tuple(written_files),
        skipped_files=tuple(skipped_files),
        created_symlinks=created_symlinks,
        ensured_directories=tuple(ensured_dirs),
        config_saved=config_saved,
    )
