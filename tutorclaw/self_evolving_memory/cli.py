"""
CLI commands for self-evolving memory system.
用户交互与确认流程 CLI 实现。
"""

import logging
import shutil
from pathlib import Path
from typing import Annotated

import typer

logger = logging.getLogger(__name__)

app = typer.Typer(help="Self-evolving memory management commands")


@app.command()
def list_skills(
    scene_type: Annotated[str | None, typer.Option(help="Filter by scene type")] = None,
    status: Annotated[str | None, typer.Option(help="Filter by status (experimental/verified/rejected)")] = None,
):
    """
    列出所有自进化 skills。
    """
    from tutorclaw.self_evolving_memory.skill_packager import SkillPackager
    from tutorclaw.self_evolving_memory.storage import StorageManager

    storage = StorageManager()
    skills = storage.list_skills(scene_type)

    if status:
        skills = [s for s in skills if s["metadata"].get("status") == status]

    if not skills:
        typer.echo("No skills found.")
        return

    typer.echo(f"\n{'='*60}")
    typer.echo(f"{'Scene Type':<20} {'Skill ID':<25} {'Status':<15} {'Confidence':<10}")
    typer.echo(f"{'-'*60}")

    for skill in skills:
        meta = skill["metadata"]
        typer.epo(
            f"{skill['scene_type']:<20} {skill['skill_id']:<25} "
            f"{meta.get('status', 'unknown'):<15} {meta.get('confidence', 0):<10.2f}"
        )

    typer.echo(f"\nTotal: {len(skills)} skills")


@app.command()
def verify(
    skill_id: Annotated[str, typer.Argument(help="Skill ID (scene_type/skill_name)")],
    force: Annotated[bool, typer.Option(help="Skip confirmation")] = False,
):
    """
    确认（验证）一个实验性 skill。
    """
    from tutorclaw.self_evolving_memory.skill_packager import SkillPackager

    parts = skill_id.split("/")
    if len(parts) != 2:
        typer.echo(f"Error: Invalid skill_id format. Use scene_type/skill_name (e.g., complex_problem/my-skill)")
        raise typer.Exit(1)

    scene_type, skill_name = parts
    packager = SkillPackager()
    skill_path = packager.skills_dir / scene_type / f"{skill_name}.md"

    if not skill_path.exists():
        typer.echo(f"Error: Skill not found: {skill_path}")
        raise typer.Exit(1)

    metadata = packager.load_metadata(skill_path)
    if not metadata:
        typer.echo(f"Error: Failed to load metadata for skill")
        raise typer.Exit(1)

    if metadata.status.value == "verified":
        typer.echo(f"Skill '{skill_id}' is already verified.")
        return

    if not force:
        typer.echo(f"\nSkill: {skill_id}")
        typer.echo(f"Description: {metadata.description}")
        typer.echo(f"Confidence: {metadata.confidence}")
        typer.echo(f"Created: {metadata.created_at}")
        confirm = typer.confirm("\nVerify this skill?")

        if not confirm:
            typer.echo("Cancelled.")
            return

    if packager.verify_skill(skill_path):
        typer.echo(f"✓ Skill '{skill_id}' has been verified.")
    else:
        typer.echo(f"Error: Failed to verify skill")
        raise typer.Exit(1)


@app.command()
def reject(
    skill_id: Annotated[str, typer.Argument(help="Skill ID (scene_type/skill_name)")],
    force: Annotated[bool, typer.Option(help="Skip confirmation")] = False,
):
    """
    拒绝并删除一个 skill。
    """
    from tutorclaw.self_evolving_memory.skill_packager import SkillPackager

    parts = skill_id.split("/")
    if len(parts) != 2:
        typer.echo(f"Error: Invalid skill_id format. Use scene_type/skill_name (e.g., complex_problem/my-skill)")
        raise typer.Exit(1)

    scene_type, skill_name = parts
    packager = SkillPackager()
    skill_path = packager.skills_dir / scene_type / f"{skill_name}.md"

    if not skill_path.exists():
        typer.echo(f"Error: Skill not found: {skill_path}")
        raise typer.Exit(1)

    if not force:
        metadata = packager.load_metadata(skill_path)
        typer.echo(f"\nSkill: {skill_id}")
        if metadata:
            typer.echo(f"Description: {metadata.description}")
            typer.echo(f"Status: {metadata.status.value}")
        confirm = typer.confirm("\nReject and delete this skill?")

        if not confirm:
            typer.echo("Cancelled.")
            return

    if packager.reject_skill(skill_path):
        typer.echo(f"✓ Skill '{skill_id}' has been rejected and deleted.")
    else:
        typer.echo(f"Error: Failed to reject skill")
        raise typer.Exit(1)


@app.command()
def delete(
    skill_id: Annotated[str, typer.Argument(help="Skill ID (scene_type/skill_name)")],
    force: Annotated[bool, typer.Option(help="Skip confirmation")] = False,
):
    """
    手动删除一个 skill。
    """
    from tutorclaw.self_evolving_memory.storage import StorageManager

    if not force:
        confirm = typer.confirm(f"Delete skill '{skill_id}'?")
        if not confirm:
            typer.echo("Cancelled.")
            return

    storage = StorageManager()
    if storage.delete_skill(skill_id):
        typer.echo(f"✓ Skill '{skill_id}' has been deleted.")
    else:
        typer.echo(f"Error: Failed to delete skill '{skill_id}'")
        raise typer.Exit(1)


@app.command()
def show(
    skill_id: Annotated[str, typer.Argument(help="Skill ID (scene_type/skill_name)")],
):
    """
    显示 skill 详情。
    """
    from tutorclaw.self_evolving_memory.storage import StorageManager

    parts = skill_id.split("/")
    if len(parts) != 2:
        typer.echo(f"Error: Invalid skill_id format. Use scene_type/skill_name (e.g., complex_problem/my-skill)")
        raise typer.Exit(1)

    scene_type, skill_name = parts
    storage = StorageManager()

    content, metadata = storage.load_skill(scene_type, skill_name)
    if content is None:
        typer.echo(f"Error: Skill not found: {skill_id}")
        raise typer.Exit(1)

    typer.echo(f"\n{'='*60}")
    typer.echo(f"Skill: {skill_id}")
    typer.echo(f"{'='*60}")
    typer.echo(f"\nMetadata:")
    typer.echo(f"  Status: {metadata.get('status', 'unknown')}")
    typer.echo(f"  Confidence: {metadata.get('confidence', 0):.2f}")
    typer.echo(f"  Created: {metadata.get('createdAt', 'unknown')}")
    typer.echo(f"  Tags: {', '.join(metadata.get('tags', []))}")
    typer.echo(f"\nContent:")
    typer.echo(f"{'-'*40}")
    typer.echo(content)


@app.command()
def stats():
    """
    显示存储统计信息。
    """
    from tutorclaw.self_evolving_memory.storage import StorageManager

    storage = StorageManager()
    stats = storage.get_storage_stats()

    typer.echo(f"\n{'='*40}")
    typer.echo("Self-Evolving Memory Storage Stats")
    typer.echo(f"{'='*40}")
    typer.epo(f"Total Skills: {stats['total_skills']}")
    typer.epo(f"Max Capacity: {stats['max_capacity']}")
    typer.epo(f"Utilization: {stats['utilization']}")
    typer.epo(f"\nBy Type:")
    for scene_type, count in stats["by_type"].items():
        typer.epo(f"  {scene_type}: {count}")


@app.command()
def search(
    query: Annotated[str, typer.Argument(help="Search query")],
    top_k: Annotated[int, typer.Option(help="Number of results")] = 5,
):
    """
    检索相关记忆。
    """
    from tutorclaw.self_evolving_memory.memory_retrieval import MemoryRetrieval

    retrieval = MemoryRetrieval()
    results = retrieval.retrieve(query, top_k=top_k)

    if not results:
        typer.echo("No relevant memories found.")
        return

    typer.epo(f"\n{'='*60}")
    typer.echo(f"Top {len(results)} results for: '{query}'")
    typer.epo(f"{'='*60}")

    for i, result in enumerate(results, 1):
        typer.echo(f"\n{i}. {result.skill_path.name}")
        typer.echo(f"   Score: {result.score:.3f}")
        typer.echo(f"   Reason: {result.reason}")


if __name__ == "__main__":
    app()
