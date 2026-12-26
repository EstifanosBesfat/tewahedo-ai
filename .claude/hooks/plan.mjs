// Keeps the month plan true. One script, two hooks (see .claude/settings.json):
//   SessionStart  gives Claude the plan, so it can say where we stopped.
//   Stop          asks Claude to update the plan when work changed and the plan did not.
//
// The plan in use is the newest docs/month-plan-*.md. To know what changed, the script takes a
// snapshot of the project (a Git tree) and compares it with the snapshot from the last plan update.
// It works the same for committed and uncommitted work, and never touches the user's staged files.
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const PROGRESS_HEADINGS = /^## (Where we stopped|Week \d)/;
const NOT_WORK = /^(docs|\.claude|\.cursor)\//;
const MAX_PLAN = 7000; // Claude Code shortens long hook output, so stay well below its limit.
const MAX_FILES = 15;

function git(root, args, env = {}) {
  return execFileSync("git", ["-C", root, ...args], {
    encoding: "utf8",
    env: { ...process.env, ...env },
    maxBuffer: 64 * 1024 * 1024,
    stdio: ["ignore", "pipe", "ignore"],
  });
}

function attempt(action) {
  try {
    return action();
  } catch {
    return null;
  }
}

function findProject(folders) {
  for (const folder of folders.filter(Boolean)) {
    const root = attempt(() => git(folder, ["rev-parse", "--show-toplevel"]).trim());
    if (!root || !existsSync(join(root, "docs"))) continue;
    const plan = readdirSync(join(root, "docs")).filter((name) => /^month-plan-.*\.md$/.test(name)).sort().pop();
    if (plan) return { root, plan: `docs/${plan}`, gitDir: git(root, ["rev-parse", "--absolute-git-dir"]).trim() };
  }
  return null;
}

function snapshot({ root, gitDir }) {
  const index = join(gitDir, `plan-hook-index-${process.pid}`);
  try {
    // Starting from a copy of the real index lets Git skip the files that did not change.
    if (existsSync(join(gitDir, "index"))) copyFileSync(join(gitDir, "index"), index);
    const env = { GIT_INDEX_FILE: index };
    // One unreadable file must not hide the rest, so this result is not checked.
    spawnSync("git", ["-C", root, "add", "-A", "--ignore-errors"], { env: { ...process.env, ...env }, stdio: "ignore" });
    return git(root, ["write-tree"], env).trim();
  } finally {
    rmSync(index, { force: true });
  }
}

function lastPlanUpdate({ root, plan }, state) {
  if (state.tree && attempt(() => git(root, ["cat-file", "-e", state.tree])) !== null) return state.tree;
  const commit = git(root, ["log", "-1", "--format=%H", "--", plan]).trim();
  return commit ? `${commit}^{tree}` : null;
}

// Work done since the plan was last updated. Empty when the plan was updated along with it.
function checkWork(project, state) {
  const now = snapshot(project);
  const before = lastPlanUpdate(project, state);
  if (!before) return { now, planUpdated: true, work: [] };
  const changed = git(project.root, ["diff", "--name-only", "--no-renames", "-z", before, now]).split("\0").filter(Boolean);
  const planUpdated = changed.includes(project.plan);
  return { now, planUpdated, work: planUpdated ? [] : changed.filter((path) => !NOT_WORK.test(path)) };
}

function list(lines) {
  const shown = lines.slice(0, MAX_FILES).map((line) => `- ${line}`);
  if (lines.length > MAX_FILES) shown.push(`- and ${lines.length - MAX_FILES} more`);
  return shown.join("\n");
}

function progressParts(text) {
  const parts = text.split(/^(?=## )/m).filter((part) => PROGRESS_HEADINGS.test(part));
  const progress = (parts.length ? parts.join("") : text).trim();
  return progress.length > MAX_PLAN ? `${progress.slice(0, MAX_PLAN)}\n[shortened: read the file for the rest]` : progress;
}

function onSessionStart(project, state, input) {
  const { work } = checkWork(project, state);
  const parts = [
    `This project's plan is ${project.plan}. These are its progress parts; read the file for the rest.`,
    progressParts(readFileSync(join(project.root, project.plan), "utf8")),
    `Last commits:\n${git(project.root, ["log", "-5", "--date=short", "--format=- %ad %h %s"]).trim()}`,
  ];
  if (work.length) {
    parts.push(
      `The plan is out of date. These files changed after its last update:\n${list(work)}\n` +
        "Find out what was done from the files and commits, and bring the plan up to date.",
    );
  }
  if (input.source !== "compact") {
    parts.push(
      "Begin your first reply by telling the user, in a few lines of simple English, where we stopped: " +
        "what is done, what is not done, what is next, and what waits on them. Then do what they asked.",
    );
  }
  parts.push(
    "Whenever you change code, add a feature or fix a bug, update the plan before your final answer: " +
      'rewrite "Where we stopped" and correct the state of every task the work touched.',
  );
  return { hookSpecificOutput: { hookEventName: "SessionStart", additionalContext: parts.join("\n\n") } };
}

function onStop(project, state, input, save) {
  if (input.permission_mode === "plan") return null;
  const { now, planUpdated, work } = checkWork(project, state);
  if (planUpdated) {
    save({ tree: now });
    return null;
  }
  if (!work.length) return null;

  // Ask once for the same work, and never twice in a row, so Claude can always finish.
  if (state.asked === now || (state.asked && input.stop_hook_active)) {
    save({ ...state, asked: now });
    return input.stop_hook_active
      ? { systemMessage: `The plan was not updated for the latest work. ${project.plan} is out of date.` }
      : null;
  }
  save({ ...state, asked: now });
  return {
    decision: "block",
    reason:
      `Work changed but ${project.plan} was not updated. Files changed since its last update:\n${list(work)}\n\n` +
      'Update it now. Rewrite "Where we stopped" (date, done, not done, next, waiting on the lead) and correct the ' +
      "state of every task this work touched. Write only what was really done and checked, and say what is " +
      "unfinished or untested. If the work is committed, commit the plan too. " +
      "Then finish with your full answer to the user, with one line about what changed in the plan.",
  };
}

function main() {
  const input = JSON.parse(readFileSync(0, "utf8"));
  const project = findProject([input.cwd, process.env.CLAUDE_PROJECT_DIR]);
  if (!project) return null;
  const stateFile = join(project.gitDir, "plan-hook.json");
  const state = attempt(() => JSON.parse(readFileSync(stateFile, "utf8"))) ?? {};
  const save = (next) => writeFileSync(stateFile, JSON.stringify(next));
  if (input.hook_event_name === "SessionStart") return onSessionStart(project, state, input);
  if (input.hook_event_name === "Stop") return onStop(project, state, input, save);
  return null;
}

let result;
try {
  result = main();
} catch (error) {
  // A broken hook must never stop the work, but it must not fail in silence either.
  result = { systemMessage: `The plan hook could not run: ${error.message}` };
}
if (result) process.stdout.write(JSON.stringify(result));
