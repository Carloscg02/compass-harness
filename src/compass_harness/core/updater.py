"""Motor de sincronizacion y actualizacion determinista del arnes Compass."""

from dataclasses import dataclass
from pathlib import Path

from compass_harness.core.config_state import (
    LocalFileStatus,
    TemplateStatus,
    UnsafePathError,
    classify_managed_files,
    content_hash,
    extract_project_config,
    inspect_local_file,
    load_managed_hashes,
    managed_bundle_paths,
    persist_project_config,
    safe_write_text,
    save_project_config,
)
from compass_harness.core.installer import (
    SymlinkSpec,
    _apply_symlinks,
    _compute_symlinks,
    _get_bundle_files,
    _symlink_needs_repair,
)
from compass_harness.core.renderer import ProjectConfig

__all__ = [
    "UpdatePlan",
    "UpdateResult",
    "apply_update",
    "extract_project_config",
    "plan_update",
    "save_project_config",
]


@dataclass(frozen=True)
class UpdatePlan:
    """Plan determinista de actualizacion sin efectos secundarios."""

    config: ProjectConfig
    files_to_update: tuple[str, ...]
    preserved_files: tuple[str, ...]
    symlinks_to_repair: tuple[SymlinkSpec, ...]
    preserved_conflicts: tuple[str, ...] = ()
    up_to_date_files: tuple[str, ...] = ()
    files_to_adopt: tuple[str, ...] = ()


@dataclass(frozen=True)
class UpdateResult:
    """Resultado tras la aplicacion de la actualizacion en disco."""

    updated_files: tuple[str, ...]
    skipped_files: tuple[str, ...]
    repaired_symlinks: tuple[str, ...]
    preserved_files: tuple[str, ...]
    config_saved: bool = False
    preserved_conflicts: tuple[str, ...] = ()
    adopted_files: tuple[str, ...] = ()


def _is_stateless_path(rel_path: str) -> bool:
    """Identifica activos de infraestructura actualizables sin tocar memoria viva."""
    return rel_path.startswith(".compass/skills/") or rel_path in ("AGENTS.md", "CLAUDE.md")


def plan_update(root: Path, config: ProjectConfig, force: bool = False) -> UpdatePlan:
    """Calcula el plan determinista de actualizacion sin efectos secundarios."""
    target_root = root.resolve()
    bundle = _get_bundle_files(config)
    managed_paths = set(managed_bundle_paths(bundle))
    managed_hashes = load_managed_hashes(target_root)
    statuses = {
        item.path: item.status
        for item in classify_managed_files(target_root, bundle, managed_hashes)
    }

    files_to_update: list[str] = []
    up_to_date_files: list[str] = []
    files_to_adopt: list[str] = []
    preserved_conflicts: list[str] = []
    preserved_set: set[str] = set()

    for rel_path in sorted(bundle):
        if not _is_stateless_path(rel_path):
            preserved_set.add(rel_path)
            continue
        if rel_path in managed_paths:
            status = statuses[rel_path]
            render_digest = content_hash(bundle[rel_path])
            if status is TemplateStatus.UNSAFE:
                preserved_conflicts.append(rel_path)
                continue
            if status is TemplateStatus.CURRENT:
                if force:
                    files_to_update.append(rel_path)
                else:
                    up_to_date_files.append(rel_path)
                    if managed_hashes.get(rel_path) != render_digest:
                        files_to_adopt.append(rel_path)
            elif status is TemplateStatus.OUTDATED or status is TemplateStatus.MISSING:
                files_to_update.append(rel_path)
            elif force:
                files_to_update.append(rel_path)
            else:
                preserved_conflicts.append(rel_path)
            continue

        file_status, disk_text = inspect_local_file(target_root, rel_path)
        if file_status is LocalFileStatus.UNSAFE:
            preserved_conflicts.append(rel_path)
            continue
        if file_status is LocalFileStatus.UNREADABLE and not force:
            preserved_conflicts.append(rel_path)
            continue
        is_current = (
            file_status is LocalFileStatus.OK
            and disk_text is not None
            and content_hash(disk_text) == content_hash(bundle[rel_path])
        )
        if force or not is_current:
            files_to_update.append(rel_path)
        else:
            up_to_date_files.append(rel_path)

    # Identificar y registrar archivos de memoria viva existentes en disco
    for folder in (
        "docs/brain/modules",
        "docs/brain/decisions",
        "docs/brain/operations",
        "specs",
        "guides",
    ):
        folder_path = target_root / folder
        if folder_path.is_dir():
            for item in folder_path.rglob("*"):
                if item.is_file():
                    preserved_set.add(item.relative_to(target_root).as_posix())

    if (target_root / "docs" / "brain" / "design.md").is_file():
        preserved_set.add("docs/brain/design.md")

    symlinks = _compute_symlinks(config.target_assistants)
    symlinks_to_repair = tuple(
        symlink
        for symlink in symlinks
        if _symlink_needs_repair(target_root, symlink, force=force)
    )

    return UpdatePlan(
        config=config,
        files_to_update=tuple(sorted(files_to_update)),
        preserved_files=tuple(sorted(preserved_set)),
        symlinks_to_repair=symlinks_to_repair,
        preserved_conflicts=tuple(sorted(preserved_conflicts)),
        up_to_date_files=tuple(sorted(up_to_date_files)),
        files_to_adopt=tuple(sorted(files_to_adopt)),
    )


def apply_update(
    root: Path, config: ProjectConfig, force: bool = False
) -> UpdateResult:
    """Aplica la actualizacion del arnes en disco garantizando la inmutabilidad de la memoria viva."""
    target_root = root.resolve()
    plan = plan_update(target_root, config, force=force)
    bundle = _get_bundle_files(config)
    managed_paths = set(managed_bundle_paths(bundle))
    previous_hashes = load_managed_hashes(target_root)
    updated_hashes = {
        path: digest
        for path, digest in previous_hashes.items()
        if path in managed_paths
    }

    updated_files: list[str] = []
    skipped_files: list[str] = []
    adopted_files: list[str] = []
    preserved_conflicts = list(plan.preserved_conflicts)

    for rel_path in plan.files_to_update:
        new_content = bundle[rel_path]
        try:
            safe_write_text(target_root, rel_path, new_content)
        except UnsafePathError:
            if rel_path not in preserved_conflicts:
                preserved_conflicts.append(rel_path)
            continue
        updated_files.append(rel_path)
        if rel_path in managed_paths:
            updated_hashes[rel_path] = content_hash(new_content)

    for rel_path in plan.up_to_date_files:
        skipped_files.append(rel_path)
        if rel_path in managed_paths:
            render_digest = content_hash(bundle[rel_path])
            if updated_hashes.get(rel_path) != render_digest:
                updated_hashes[rel_path] = render_digest
                adopted_files.append(rel_path)

    repaired_symlinks = _apply_symlinks(
        target_root, plan.symlinks_to_repair, force=force
    )
    _, config_saved = persist_project_config(target_root, config, updated_hashes)

    return UpdateResult(
        updated_files=tuple(sorted(updated_files)),
        skipped_files=tuple(sorted(skipped_files)),
        repaired_symlinks=repaired_symlinks,
        preserved_files=plan.preserved_files,
        config_saved=config_saved,
        preserved_conflicts=tuple(sorted(preserved_conflicts)),
        adopted_files=tuple(sorted(adopted_files)),
    )
