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
    # Roles are personas: no generated agent is restricted on any surface.
    limits = ("tools:", "disallowedTools:", "permissionMode:", "sandbox_mode", "permission:", "deny", "effect: ask")
    for folder in (".claude", ".codex", ".opencode", ".github"):
        for path in (root / folder / "agents").iterdir():
            if path.name == ".agentsync-manifest":
                continue
            head = path.read_text().split("developer_instructions" if folder == ".codex" else "\n---\n")[0]
            assert not [v for v in limits if v in head], path
            if folder == ".opencode":
                assert 'permissions:\n  - action: "*"\n    resource: "*"\n    effect: allow' in head
    assert "model: sonnet" in read(".claude/agents/engineer-mechanical.md")
    assert "model: fable" in read(".claude/agents/architect.md")
    assert "model: opus" in read(".claude/agents/engineer.md")
    assert "model:" not in read(".github/agents/engineer.agent.md")
    for suffix, model in [("astra", "openai/gpt-6.3-astra"), ("fable", "claude-agent/fable")]:
        reviewer = read(f".opencode/agents/code-reviewer-{suffix}.md")
        assert all(v in reviewer for v in ("model: " + model, "effect: allow"))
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
    # An explicit restriction still wins, in either OpenCode spelling, and the
    # retired access key does nothing.
    role = source / "roles/librarian.md"
    original = role.read_text()
    role.write_text(original.replace("effort:", "access: read-only\neffort:").replace(
        "claude:\n", "claude:\n  tools: [Read]\n").replace("opencode:\n", "opencode:\n  permission:\n    edit: deny\n"))
    sync(source)
    assert "tools:\n  - Read\n" in read(".claude/agents/librarian.md")
    assert "sandbox_mode" not in read(".codex/agents/librarian.toml")
    assert "permission:\n  edit: deny" in read(".opencode/agents/librarian.md")
    assert "permissions:" not in read(".opencode/agents/librarian.md")
    role.write_text(original)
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


def versions():
    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"]
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    assert market["plugins"][0]["version"] == version
    assert json.loads((ROOT / "package.json").read_text())["version"] == version
    skill = (ROOT / "skills/agentsync/SKILL.md").read_text()
    assert f"**This skill is agentsync `{version}`.**" in skill
    assert f"- **{version}** — " in skill


def fleet(home):
    home = home.resolve()
    projects = home / "my projects"
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"))

    def run(*args, code=0):
        result = subprocess.run(["bash", ROOT / "skills/agentsync/scripts/fleet.sh", *args],
                                env=env, capture_output=True, text=True)
        assert result.returncode == code, result.stdout + result.stderr
        return result.stdout

    def git(root, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c",
                        "commit.gpgsign=false", *args], cwd=root, check=True, capture_output=True)

    def commit(root):
        git(root, "init")
        git(root, "add", "-A")
        git(root, "commit", "-m", "init")

    def stamp(source, version):
        conf = source / "agentsync.conf"
        lines = [line for line in conf.read_text().splitlines() if not line.startswith("AGENTSYNC_VERSION=")]
        conf.write_text("\n".join([*lines, *([f'AGENTSYNC_VERSION="{version}"'] if version else [])]) + "\n")

    def project(name, version="0.4.1", repo=True):
        root = projects / name
        source = scaffold(root)
        stamp(source, version)
        sync(source)
        if repo:
            commit(root)
        return root

    ready = project("ready")
    git(ready, "remote", "add", "origin", "https://example.com/ready.git")
    git(ready, "worktree", "add", str(projects / "linked"))
    shutil.copytree(ready, projects / "staging/deep/clone", ignore=shutil.ignore_patterns("worktrees"))
    shutil.copytree(ready / "agents", ready / "fixtures/copy/agents")
    git(ready, "add", "-A")
    git(ready, "commit", "-m", "fixture")
    project("current", json.loads((ROOT / "package.json").read_text())["version"])
    skill = (ROOT / "skills/agentsync/SKILL.md").read_text()
    project("unchanged", skill.split("Last version with project changes: `")[1].split("`")[0])
    project("newer", "99.0.0")
    project("loose", repo=False)
    (project("dirty") / "agents/roles/engineer.md").write_text("edited")
    (project("unrelated") / "app.txt").write_text("not an agent file")
    old = project("old", None)
    shutil.rmtree(old / "agents/roles")
    git(old, "commit", "-am", "legacy")
    # A project can drop every role on purpose; that isn't the legacy layout.
    bare = project("bare")
    shutil.rmtree(bare / "agents/roles")
    git(bare, "commit", "-am", "no roles")
    # A workspace whose source dir is its own repo.
    commit(project("workspace", repo=False) / "agents")
    # Listing must not execute a project's configuration.
    hostile = project("hostile")
    with (hostile / "agents/agentsync.conf").open("a") as conf:
        conf.write(f"touch '{home}/executed'\n")
    git(hostile, "commit", "-am", "conf")

    def listing(*roots):
        rows = [line.split("\t") for line in run("list", *roots).splitlines()[1:]]
        assert all(len(row) == 6 for row in rows)
        return {str(Path(row[4]).relative_to(projects)): row[0] for row in rows}

    expected = {"ready/agents": "ready", "linked/agents": "worktree",
                "staging/deep/clone/agents": "duplicate", "ready/fixtures/copy/agents": "nested",
                "current/agents": "current", "unchanged/agents": "current", "newer/agents": "newer", "loose/agents": "unversioned",
                "dirty/agents": "dirty", "unrelated/agents": "ready", "old/agents": "legacy",
                "bare/agents": "ready", "workspace/agents": "ready", "hostile/agents": "ready"}
    before = snapshot(projects)
    assert listing() == expected
    assert not (home / "executed").exists()
    assert listing(str(projects / "ready")) == {k: v for k, v in expected.items() if k.startswith("ready/")}
    config = home / ".config/agentsync/fleet.conf"
    config.parent.mkdir(parents=True)
    config.write_text("# fleet\nroot ~/my projects\nskip ~/my projects/staging\nskip ~/my projects/ready/fixtures")
    assert listing() == {k: v for k, v in expected.items() if "staging" not in k and "fixtures" not in k}
    config.write_text("root ~/gone\n")
    run("list", code=1)

    source = str(ready / "agents")
    run("drift", source)
    # The user's own files are preserved by the sync, so they aren't drift.
    (ready / ".claude/agents/mine.md").write_text("private")
    run("drift", source)
    assert {f: b for f, b in snapshot(projects).items() if f.name != "mine.md" and ".git" not in f.parts} == \
           {f: b for f, b in before.items() if ".git" not in f.parts}
    edited = ready / ".claude/agents/architect.md"
    edited.write_text(edited.read_text() + "hand edit\n")
    assert "+hand edit" in run("drift", source, code=3)
    assert edited.read_text().endswith("hand edit\n")
    run("drift", str(projects), code=1)


if __name__ == "__main__":
    versions()
    with tempfile.TemporaryDirectory() as tmp:
        fleet(Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        standalone(Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))
    print("AgentSync smoke tests passed")
