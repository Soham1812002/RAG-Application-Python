#!/usr/bin/env python3
"""Validate the canonical agent framework.

Checks required paths, YAML syntax, agent/skill sections, workflow references,
task dependency graphs and cross-file path references.

Usage:
    python3 .agents/tools/validate.py
    python3 .agents/tools/validate.py --strict

Requires PyYAML (tooling only; the framework itself has no runtime dependency).
Exit codes: 0 = ok, 1 = validation errors, 2 = missing dependency.
"""

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - environment guard
    print(
        "ERROR: PyYAML is required to validate the framework.\n"
        "Install it in a local tooling environment (for example: "
        "python3 -m pip install --user pyyaml) or run validation in CI.",
        file=sys.stderr,
    )
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[2]
AGENTS_DIR = ROOT / ".agents"

AGENT_SECTIONS = [
    "Role",
    "Responsibilities",
    "Capabilities",
    "Required Inputs",
    "Expected Outputs",
    "Execution Process",
    "Restrictions and Permissions",
    "Quality Standards",
    "Completion Criteria",
    "Handoff",
]
SKILL_SECTIONS = [
    "Purpose",
    "When to Use",
    "Required Context",
    "Procedure",
    "Validation Requirements",
    "Expected Results",
]
PSEUDO_AGENTS = {"orchestrator", "owning-agent"}
HOOK_EVENTS = {
    "session_start",
    "pre_tool_use",
    "post_edit",
    "pre_commit",
    "task_complete",
}
HOOK_ACTIONS = {"instruct", "run", "require_approval", "deny"}
FAILURE_MODES = {"block", "warn", "ask", "revert_step", "stop", "return_to_fix"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
HEADING_RE = re.compile(r"^##\s+(?:\d+\.\s+)?(.+?)\s*$", re.MULTILINE)
PATH_TOKEN_RE = re.compile(r"`([^`\n]+)`")


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, path, message):
        self.errors.append((str(path), message))

    def warn(self, path, message):
        self.warnings.append((str(path), message))

    def print(self):
        for path, message in self.errors:
            print(f"ERROR  {path}: {message}")
        for path, message in self.warnings:
            print(f"WARN   {path}: {message}")
        print(f"\n{len(self.errors)} error(s), {len(self.warnings)} warning(s)")


def load_yaml(path, report):
    try:
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        report.error(path, f"invalid YAML: {exc}")
    except OSError as exc:
        report.error(path, f"cannot read file: {exc}")
    return None


def split_frontmatter(path, report):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        report.error(path, f"cannot read file: {exc}")
        return None, None
    match = FRONTMATTER_RE.match(text)
    if not match:
        report.error(path, "missing YAML frontmatter block")
        return None, text
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        report.error(path, f"invalid frontmatter YAML: {exc}")
        return None, text[match.end() :]
    return meta, text


def headings(body):
    found = []
    for match in HEADING_RE.finditer(body or ""):
        found.append(re.sub(r"[^a-z0-9 ]", "", match.group(1).strip().lower()))
    return found


def has_section(found, expected):
    key = re.sub(r"[^a-z0-9 ]", "", expected.lower())
    return any(item == key or item.startswith(key) for item in found)


def check_required_paths(manifest, report):
    paths = (manifest or {}).get("paths", {})
    required = [
        "orchestrator",
        "agents",
        "skills",
        "workflows",
        "policies",
        "hooks",
        "runtimes",
        "docs",
        "tools",
    ]
    for key in required:
        value = paths.get(key)
        if not value:
            report.error(".agents/manifest.yaml", f"paths.{key} is missing")
            continue
        if not (ROOT / value).exists():
            report.error(".agents/manifest.yaml", f"paths.{key} does not exist: {value}")
    if not (ROOT / "AGENT.md").is_file():
        report.error("AGENT.md", "canonical orchestrator is missing")


def check_manifest(manifest, report):
    if not manifest:
        return
    if manifest.get("apiVersion") != "agent-framework/v1":
        report.error(".agents/manifest.yaml", "apiVersion must be agent-framework/v1")
    if manifest.get("kind") != "Manifest":
        report.error(".agents/manifest.yaml", "kind must be Manifest")
    metadata = manifest.get("metadata") or {}
    if not metadata.get("name") or not metadata.get("version"):
        report.error(".agents/manifest.yaml", "metadata.name and metadata.version are required")

    project = manifest.get("project") or {}
    stack = project.get("stack") or {}
    if stack.get("framework") != "fastapi":
        report.warn(".agents/manifest.yaml", "project.stack.framework is not fastapi")
    if not project.get("commands"):
        report.warn(
            ".agents/manifest.yaml", "project.commands is empty; validation fallbacks will be used"
        )

    for section in ("agents", "skills", "workflows", "policies"):
        entries = manifest.get(section) or []
        if not isinstance(entries, list):
            report.error(".agents/manifest.yaml", f"{section} must be a list")
            continue
        seen = set()
        for entry in entries:
            if not isinstance(entry, dict):
                report.error(".agents/manifest.yaml", f"{section} entries must be mappings")
                continue
            entry_id = entry.get("id")
            if not entry_id or not ID_RE.match(str(entry_id)):
                report.error(".agents/manifest.yaml", f"invalid {section} id: {entry_id!r}")
                continue
            if entry_id in seen:
                report.error(".agents/manifest.yaml", f"duplicate {section} id {entry_id!r}")
            seen.add(entry_id)
            path = entry.get("path")
            if not path:
                report.error(".agents/manifest.yaml", f"{section} {entry_id!r} has no path")
            elif not (ROOT / path).exists():
                report.error(".agents/manifest.yaml", f"{entry_id} path does not exist: {path}")


def check_registry_completeness(manifest, report):
    if not manifest:
        return
    paths = manifest.get("paths", {})
    agents_dir = ROOT / paths.get("agents", ".agents/agents")
    skills_dir = ROOT / paths.get("skills", ".agents/skills")
    workflows_dir = ROOT / paths.get("workflows", ".agents/workflows")
    policies_dir = ROOT / paths.get("policies", ".agents/policies")

    declared_agents = {a.get("id") for a in manifest.get("agents") or [] if isinstance(a, dict)}
    declared_skills = {s.get("id") for s in manifest.get("skills") or [] if isinstance(s, dict)}
    declared_workflows = {
        w.get("id") for w in manifest.get("workflows") or [] if isinstance(w, dict)
    }
    declared_policies = {p.get("id") for p in manifest.get("policies") or [] if isinstance(p, dict)}

    on_disk_agents = {p.parent.name for p in agents_dir.glob("*/AGENT.md")}
    on_disk_skills = {p.parent.name for p in skills_dir.glob("*/SKILL.md")}
    on_disk_workflows = {p.stem for p in workflows_dir.glob("*.yaml")}
    on_disk_policies = {p.stem for p in policies_dir.glob("*.md")}

    for label, declared, on_disk in (
        ("agent", declared_agents, on_disk_agents),
        ("skill", declared_skills, on_disk_skills),
        ("workflow", declared_workflows, on_disk_workflows),
        ("policy", declared_policies, on_disk_policies),
    ):
        for missing in sorted(declared - on_disk):
            report.error(
                ".agents/manifest.yaml", f"declared {label} {missing!r} has no file on disk"
            )
        for extra in sorted(on_disk - declared):
            report.warn(
                ".agents/manifest.yaml", f"{label} {extra!r} exists on disk but is not declared"
            )


def check_registry_links(manifest, report):
    if not manifest:
        return
    agents = {
        entry.get("id"): entry
        for entry in manifest.get("agents") or []
        if isinstance(entry, dict) and entry.get("id")
    }
    skills = {
        entry.get("id"): entry
        for entry in manifest.get("skills") or []
        if isinstance(entry, dict) and entry.get("id")
    }
    workflows = {
        entry.get("id"): entry
        for entry in manifest.get("workflows") or []
        if isinstance(entry, dict) and entry.get("id")
    }

    for agent_id, agent in agents.items():
        for skill_id in agent.get("skills") or []:
            if skill_id not in skills:
                report.error(
                    ".agents/manifest.yaml",
                    f"agent {agent_id!r} references unknown skill {skill_id!r}",
                )
            elif agent_id not in (skills[skill_id].get("used_by") or []):
                report.error(
                    ".agents/manifest.yaml",
                    f"agent {agent_id!r} lists skill {skill_id!r} but skill.used_by omits the agent",
                )
        for workflow_id in agent.get("workflows") or []:
            if workflow_id not in workflows:
                report.error(
                    ".agents/manifest.yaml",
                    f"agent {agent_id!r} references unknown workflow {workflow_id!r}",
                )
                continue
            entry = workflows[workflow_id]
            participants = set(entry.get("required_agents") or [])
            participants |= set(entry.get("optional_agents") or [])
            participants |= set(entry.get("required_one_of") or [])
            if agent_id not in participants:
                report.error(
                    ".agents/manifest.yaml",
                    f"agent {agent_id!r} lists workflow {workflow_id!r} but is not a participant",
                )

    for skill_id, skill in skills.items():
        for agent_id in skill.get("used_by") or []:
            if agent_id not in agents:
                report.error(
                    ".agents/manifest.yaml",
                    f"skill {skill_id!r} references unknown agent {agent_id!r}",
                )
            elif skill_id not in (agents[agent_id].get("skills") or []):
                report.error(
                    ".agents/manifest.yaml",
                    f"skill {skill_id!r} is used by {agent_id!r} but the agent does not list it",
                )
        for workflow_id in skill.get("workflows") or []:
            if workflow_id not in workflows:
                report.error(
                    ".agents/manifest.yaml",
                    f"skill {skill_id!r} references unknown workflow {workflow_id!r}",
                )
            elif skill_id not in (workflows[workflow_id].get("skills") or []):
                report.error(
                    ".agents/manifest.yaml",
                    f"skill {skill_id!r} lists workflow {workflow_id!r} but the workflow does not list the skill",
                )


def check_workflow_summaries(manifest, report):
    if not manifest:
        return
    for entry in manifest.get("workflows") or []:
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        workflow_id = entry["id"]
        path = ROOT / str(entry.get("path", ""))
        if not path.is_file():
            continue
        data = load_yaml(path, report)
        if not isinstance(data, dict):
            continue
        actual = data.get("agents") or {}
        for workflow_key, manifest_key in (
            ("required", "required_agents"),
            ("optional", "optional_agents"),
            ("required_one_of", "required_one_of"),
        ):
            expected = set(entry.get(manifest_key) or [])
            found = set(actual.get(workflow_key) or [])
            if expected != found:
                report.error(
                    ".agents/manifest.yaml",
                    f"workflow {workflow_id!r} {manifest_key} mismatch: manifest={sorted(expected)} yaml={sorted(found)}",
                )


def check_agent(agent_id, path, report):
    meta, body = split_frontmatter(path, report)
    if meta is None:
        return
    if meta.get("name") != agent_id:
        report.error(path, f"frontmatter name must match directory {agent_id!r}")
    if not meta.get("description"):
        report.error(path, "description is required")
    elif len(str(meta.get("description"))) < 30:
        report.warn(path, "description is very short; it drives agent selection")
    if not meta.get("version"):
        report.warn(path, "version is missing")
    found = headings(body)
    for section in AGENT_SECTIONS:
        if not has_section(found, section):
            report.error(path, f"missing section: {section}")
    metadata = meta.get("metadata") or {}
    if not isinstance(metadata, dict):
        report.warn(path, "metadata should be a mapping")


def check_skill(skill_id, path, report):
    meta, body = split_frontmatter(path, report)
    if meta is None:
        return
    if meta.get("name") != skill_id:
        report.error(path, f"frontmatter name must match directory {skill_id!r}")
    if not meta.get("description"):
        report.error(path, "description is required")
    found = headings(body)
    for section in SKILL_SECTIONS:
        if not has_section(found, section):
            report.error(path, f"missing section: {section}")


def check_cycle(nodes, edges, label, path, report):
    state = {}

    def visit(node, stack):
        if state.get(node) == 1:
            cycle = " -> ".join(stack + [node])
            report.error(path, f"{label} dependency cycle: {cycle}")
            return
        if state.get(node) == 2:
            return
        state[node] = 1
        for dep in edges.get(node, []):
            if dep in nodes:
                visit(dep, stack + [node])
        state[node] = 2

    for node in nodes:
        visit(node, [])


def check_workflow(workflow_id, path, agent_ids, skill_ids, policy_ids, report):
    data = load_yaml(path, report)
    if data is None:
        return
    if data.get("id") != workflow_id:
        report.error(path, f"id must match filename {workflow_id!r}")
    if data.get("kind") != "Workflow":
        report.error(path, "kind must be Workflow")
    for key in ("trigger", "agents", "execution", "validation", "approvals"):
        if key not in data:
            report.error(path, f"missing required key: {key}")

    trigger = data.get("trigger") or {}
    if not trigger.get("intents") and not trigger.get("keywords"):
        report.error(path, "trigger must define intents or keywords")
    if not trigger.get("exclude_when"):
        report.warn(path, "trigger.exclude_when is empty; overlap with other workflows is likely")

    agents = data.get("agents") or {}
    for group in ("required", "optional", "required_one_of", "conditional"):
        entries = agents.get(group) or []
        if not isinstance(entries, list):
            report.error(path, f"agents.{group} must be a list")
            continue
        for entry in entries:
            agent_id = entry.get("agent") if isinstance(entry, dict) else entry
            if not agent_id:
                report.error(path, f"agents.{group} contains an entry without an agent id")
            elif agent_id not in agent_ids:
                report.error(path, f"unknown agent referenced: {agent_id}")
    required = agents.get("required") or []
    if not required:
        report.error(path, "agents.required must not be empty")

    execution = data.get("execution") or {}
    stages = execution.get("stages") or []
    if not isinstance(stages, list) or not stages:
        report.error(path, "execution.stages must be a non-empty list")
        return
    stage_ids = [stage.get("id") for stage in stages if isinstance(stage, dict)]
    if len(stage_ids) != len(set(stage_ids)):
        report.error(path, "duplicate stage ids")
    stage_set = set(stage_ids)
    stage_index = {stage_id: index for index, stage_id in enumerate(stage_ids)}

    stage_order = execution.get("stage_order") or []
    if set(stage_order) != stage_set:
        report.error(path, "execution.stage_order must list every stage exactly once")
    order_index = {stage_id: index for index, stage_id in enumerate(stage_order)}

    stage_edges = {}
    task_edges = {}
    task_stage = {}
    task_ids = []
    for stage in stages:
        if not isinstance(stage, dict):
            report.error(path, "stage entries must be mappings")
            continue
        stage_id = stage.get("id")
        if not stage_id or not ID_RE.match(str(stage_id)):
            report.error(path, f"invalid stage id: {stage_id!r}")
            continue
        stage_agent = stage.get("agent")
        if stage_agent not in agent_ids and stage_agent not in PSEUDO_AGENTS:
            report.error(path, f"stage {stage_id!r} has unknown agent {stage_agent!r}")
        deps = stage.get("depends_on") or []
        if not isinstance(deps, list):
            report.error(path, f"stage {stage_id!r} depends_on must be a list")
            deps = []
        for dep in deps:
            if dep not in stage_set:
                report.error(path, f"stage {stage_id!r} depends on unknown stage {dep!r}")
            elif dep == stage_id:
                report.error(path, f"stage {stage_id!r} depends on itself")
            elif order_index.get(dep, -1) >= order_index.get(stage_id, -1):
                report.error(path, f"stage {stage_id!r} must appear after its dependency {dep!r}")
        stage_edges[stage_id] = deps
        for peer in stage.get("parallel_with") or []:
            if peer not in stage_set:
                report.error(path, f"stage {stage_id!r} parallel_with unknown stage {peer!r}")
        tasks = stage.get("tasks") or []
        if not isinstance(tasks, list) or not tasks:
            report.warn(path, f"stage {stage_id!r} has no tasks")
            continue
        stage_tasks = []
        for task in tasks:
            if not isinstance(task, dict):
                report.error(path, f"tasks in stage {stage_id!r} must be mappings")
                continue
            task_id = task.get("id")
            if not task_id or not ID_RE.match(str(task_id)):
                report.error(path, f"invalid task id: {task_id!r}")
                continue
            if task_id in task_stage:
                report.error(path, f"duplicate task id: {task_id}")
                continue
            task_ids.append(task_id)
            task_stage[task_id] = stage_index.get(stage_id, 0)
            stage_tasks.append(task_id)
            task_agent = task.get("agent")
            if task_agent not in agent_ids and task_agent not in PSEUDO_AGENTS:
                report.error(path, f"task {task_id!r} has unknown agent {task_agent!r}")
            if not task.get("outputs"):
                report.warn(path, f"task {task_id!r} has no outputs")
            if not task.get("done_when"):
                report.warn(path, f"task {task_id!r} has no done_when criteria")
            task_deps = task.get("depends_on") or []
            if not isinstance(task_deps, list):
                report.error(path, f"task {task_id!r} depends_on must be a list")
                task_deps = []
            task_edges[task_id] = task_deps

    for task_id, deps in task_edges.items():
        for dep in deps:
            if dep not in task_stage:
                report.error(path, f"task {task_id!r} depends on unknown task {dep!r}")
            elif dep == task_id:
                report.error(path, f"task {task_id!r} depends on itself")
            elif task_stage[dep] > task_stage[task_id]:
                report.error(path, f"task {task_id!r} depends on a later-stage task {dep!r}")

    check_cycle(set(stage_ids), stage_edges, "stage", path, report)
    check_cycle(set(task_ids), task_edges, "task", path, report)

    for group in execution.get("parallel_groups") or []:
        if not isinstance(group, dict):
            report.error(path, "parallel_groups entries must be mappings")
            continue
        for member in group.get("members") or []:
            if member not in stage_set:
                report.error(
                    path,
                    "parallel group {!r} has unknown member {!r}".format(group.get("id"), member),
                )

    validation = data.get("validation") or {}
    for step in validation.get("steps") or []:
        if not isinstance(step, dict) or not step.get("id") or not step.get("command"):
            report.error(path, "each validation step needs id and command")
            continue
        if step.get("on_failure") and step["on_failure"] not in FAILURE_MODES:
            report.warn(path, "unknown on_failure mode: {}".format(step["on_failure"]))

    for gate in (data.get("approvals") or {}).get("gates") or []:
        if not isinstance(gate, dict) or not gate.get("id"):
            report.error(path, "each approval gate needs an id")
            continue
        if gate.get("stage") and gate["stage"] not in stage_set:
            report.error(
                path,
                "approval gate {!r} references unknown stage {!r}".format(
                    gate["id"], gate["stage"]
                ),
            )
        if "blocking" not in gate:
            report.warn(path, "approval gate {!r} has no blocking flag".format(gate["id"]))

    refs = data.get("references") or {}
    for skill_id in refs.get("skills") or []:
        if skill_id not in skill_ids:
            report.error(path, f"references unknown skill: {skill_id}")
    for policy_id in refs.get("policies") or []:
        if policy_id not in policy_ids:
            report.error(path, f"references unknown policy: {policy_id}")
    for doc in refs.get("docs") or []:
        if not (ROOT / doc).exists():
            report.error(path, f"references missing doc: {doc}")


def check_hooks(report):
    path = AGENTS_DIR / "hooks" / "hooks.yaml"
    data = load_yaml(path, report)
    if data is None:
        return
    if data.get("kind") != "HookSet":
        report.error(path, "kind must be HookSet")
    seen = set()
    for hook in data.get("hooks") or []:
        if not isinstance(hook, dict):
            report.error(path, "hook entries must be mappings")
            continue
        hook_id = hook.get("id")
        if not hook_id or not ID_RE.match(str(hook_id)):
            report.error(path, f"invalid hook id: {hook_id!r}")
            continue
        if hook_id in seen:
            report.error(path, f"duplicate hook id: {hook_id}")
        seen.add(hook_id)
        if hook.get("event") not in HOOK_EVENTS:
            report.error(
                path, "hook {!r} has unknown event {!r}".format(hook_id, hook.get("event"))
            )
        if hook.get("action") not in HOOK_ACTIONS:
            report.error(
                path, "hook {!r} has unknown action {!r}".format(hook_id, hook.get("action"))
            )
        if hook.get("failure") and hook["failure"] not in FAILURE_MODES:
            report.warn(
                path, "hook {!r} has unknown failure mode {!r}".format(hook_id, hook["failure"])
            )
        if not hook.get("fallback"):
            report.warn(path, f"hook {hook_id!r} has no fallback")


def check_runtimes(report):
    runtimes_dir = AGENTS_DIR / "runtimes"
    for path in sorted(runtimes_dir.glob("*.yaml")):
        data = load_yaml(path, report)
        if data is None:
            continue
        if data.get("kind") != "Runtime":
            report.error(path, "kind must be Runtime")
        if data.get("id") != path.stem:
            report.error(path, f"id must match filename {path.stem!r}")
        adapter = data.get("adapter") or {}
        if not adapter.get("entrypoint"):
            report.error(path, "adapter.entrypoint is required")
        elif adapter["entrypoint"] not in {"AGENTS.md", "CLAUDE.md"}:
            report.warn(path, "unusual entrypoint: {}".format(adapter["entrypoint"]))
        capabilities = data.get("capabilities") or {}
        if not capabilities:
            report.error(path, "capabilities is required")
        for name, capability in capabilities.items():
            if isinstance(capability, dict) and "supported" not in capability:
                report.warn(path, f"capability {name!r} has no supported flag")
        if data.get("confidence") not in {"low", "medium", "high"}:
            report.warn(path, "confidence should be low, medium or high")
        if not data.get("fallbacks"):
            report.error(path, "fallbacks must document unsupported capabilities")
        entrypoint = adapter.get("entrypoint")
        if entrypoint and not (ROOT / entrypoint).exists():
            report.warn(path, f"entrypoint {entrypoint} is not generated yet; run export.py")


def check_path_references(report):
    markdown_files = [ROOT / "AGENT.md"]
    markdown_files += sorted((AGENTS_DIR / "agents").glob("*/AGENT.md"))
    markdown_files += sorted((AGENTS_DIR / "skills").glob("*/SKILL.md"))
    markdown_files += sorted((AGENTS_DIR / "policies").glob("*.md"))
    markdown_files += [AGENTS_DIR / "README.md", AGENTS_DIR / "hooks" / "README.md"]

    for path in markdown_files:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for match in PATH_TOKEN_RE.finditer(text):
            token = match.group(1).strip()
            if not token.startswith(".agents/"):
                continue
            if any(char in token for char in "*<>${}|") or token.endswith("..."):
                continue
            if not (ROOT / token).exists():
                report.warn(path, f"referenced path does not exist: {token}")


def main():
    parser = argparse.ArgumentParser(description="Validate the canonical agent framework.")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args()

    report = Report()
    manifest = load_yaml(AGENTS_DIR / "manifest.yaml", report)

    check_required_paths(manifest, report)
    check_manifest(manifest, report)
    check_registry_completeness(manifest, report)
    check_registry_links(manifest, report)
    check_workflow_summaries(manifest, report)

    agent_ids = set()
    skill_ids = set()
    policy_ids = set()

    if manifest:
        agent_ids = {a.get("id") for a in manifest.get("agents") or [] if isinstance(a, dict)}
        skill_ids = {s.get("id") for s in manifest.get("skills") or [] if isinstance(s, dict)}
        policy_ids = {p.get("id") for p in manifest.get("policies") or [] if isinstance(p, dict)}

    for path in sorted((AGENTS_DIR / "agents").glob("*/AGENT.md")):
        check_agent(path.parent.name, path, report)
    for path in sorted((AGENTS_DIR / "skills").glob("*/SKILL.md")):
        check_skill(path.parent.name, path, report)
    for path in sorted((AGENTS_DIR / "workflows").glob("*.yaml")):
        check_workflow(path.stem, path, agent_ids, skill_ids, policy_ids, report)

    check_hooks(report)
    check_runtimes(report)
    check_path_references(report)

    report.print()
    if report.errors or (args.strict and report.warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
