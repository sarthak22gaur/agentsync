"""Run with python3 tests/smoke.py. Requires Python 3.11+ and Bash."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def scaffold(root, templates=ROOT / "skills/agentsync/templates", surfaces="claude codex opencode github"):
    source = root / "agents"
    shutil.copytree(templates, source)
    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"]
    values = dict(PROJECT_NAME="sample", PROJECT_DESCRIPTION="Test project", LANGUAGES="Ruby",
                  REPO_SHAPE="single", BASE_BRANCH="main", AGENTSYNC_VERSION=version,
                  SURFACES=surfaces)
    for f in source.rglob("*"):
        if not f.is_file():
            continue
        text = f.read_text()
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        f.write_text(text)
        if f.suffix == ".tmpl":
            f.rename(f.with_suffix(""))
    truth = source / "skills/sample-ground-truth/SKILL.md"
    truth.parent.mkdir()
    truth.write_text("---\nname: sample-ground-truth\ndescription: Sample conventions\n---\n\nTest fixture.\n")
    return source


def sync(source, client="agents", success=True):
    result = subprocess.run(["bash", f"scripts/sync_{client}.sh"], cwd=source, capture_output=True, text=True)
    assert (result.returncode == 0) == success, result.stderr


def snapshot(root):
    return {f.relative_to(root): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def test(root):
    source = scaffold(root)
    sync(source)
    before = snapshot(root)
    sync(source)
    assert snapshot(root) == before
    for path in (root / ".codex").rglob("*.toml"):
        tomllib.loads(path.read_text())
    def read(path):
        return (root / path).read_text()
    assert 'model = "gpt-6.3-astra"' in read(".codex/agents/engineer-complex.toml")
    assert 'sandbox_mode = "read-only"' in read(".codex/agents/code-reviewer.toml")
    assert "model: sonnet" in read(".claude/agents/engineer-mechanical.md")
    assert "model: fable" in read(".claude/agents/architect.md")
    assert "model: opus" in read(".claude/agents/engineer.md")
    assert "model:" not in read(".github/agents/engineer.agent.md")
    for suffix, model in [("astra", "openai/gpt-6.3-astra"), ("fable", "claude-agent/fable")]:
        reviewer = read(f".opencode/agents/code-reviewer-{suffix}.md")
        assert all(v in reviewer for v in ("model: " + model, "edit: deny", "bash: ask", "task: deny"))
    assert "Review using both" in read("AGENTS.md")
    assert read(".opencode/skills/orchestrate/SKILL.md") == read(".agents/skills/orchestrate/SKILL.md")
    conf = source / "agentsync.conf"
    old = conf.read_text()
    conf.write_text(old.replace('MODEL_PROFILE="subscriptions"', 'MODEL_PROFILE="inherit"'))
    sync(source)
    assert not (root / ".opencode/agents/code-reviewer-astra.md").exists()
    assert "model:" not in read(".claude/agents/architect.md")
    assert "Review using both" not in read("AGENTS.md")
    custom = root / ".opencode/agents/code-reviewer-astra.md"
    custom.write_text("private custom role")
    conf.write_text(old)
    sync(source)
    assert custom.read_text() == "private custom role"
    role = source / "roles/engineer.md"
    role.write_text(role.read_text().replace("codex:\n", 'codex:\n  model: "custom"\n'))
    sync(source,"codex")
    assert tomllib.loads(read(".codex/agents/engineer.toml"))["model"] == "custom"
    assert not (root / ".codex/agents/engineer-complex.toml").exists()
    # A new project-local OpenCode target must not overwrite an unrelated skill.
    skill = root / ".opencode/skills/local/SKILL.md"
    skill.parent.mkdir()
    skill.write_text("user content")
    shutil.copytree(source / "skills/orchestrate", source / "skills/local")
    sync(source, "opencode")
    assert skill.read_text() == "user content"
    link = root / ".opencode/agents/architect.md"
    link.unlink()
    link.symlink_to(custom)
    sync(source, "opencode")
    assert link.is_symlink() and custom.read_text() == "private custom role"
    # Configurations predating profiles must also retain inheritance.
    conf.write_text('SURFACES="opencode"\n')
    sync(source)
    assert "model:" not in read(".opencode/agents/architect.md")
    assert "Review using both" not in read("AGENTS.md")
    conf.write_text(old+'\nMODEL_PROFILE=invalid\n')
    before = snapshot(root)
    sync(source, "opencode", success=False)
    assert snapshot(root) == before


def standalone(home):
    config = home / "custom config"
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(config))

    def install(*args, success=True):
        result = subprocess.run(["bash", ROOT / "install.sh", *args], cwd=home, env=env,
                                capture_output=True, text=True)
        assert (result.returncode == 0) == success, result.stderr

    paths = {"codex": home / ".agents/skills/agentsync",
             "opencode": config / "opencode/skills/agentsync",
             "claude": home / ".claude/skills/agentsync"}
    for client, link in paths.items():
        install(client)
        install(client)
        assert link.resolve() == ROOT / "skills/agentsync"
        root = home / client
        source = scaffold(root, link / "templates", client)
        sync(source)
        assert (root / "AGENTS.md").is_file()
        assert list((root / f".{client}/agents").glob("architect.*"))
        for other in paths.keys() - {client}:
            assert not (root / f".{other}").exists()
        before = snapshot(root)
        sync(source)
        assert snapshot(root) == before
        install("--remove", client)
        assert not link.is_symlink()

    foreign = paths["opencode"]
    foreign.mkdir()
    install("codex", "opencode", success=False)
    assert not paths["codex"].is_symlink()
    foreign.rmdir()
    foreign.symlink_to(home / "missing")
    install("--remove", "opencode", success=False)
    assert foreign.is_symlink()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        standalone(Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))
    print("AgentSync smoke tests passed")
