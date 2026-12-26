// Run with: node --test .claude/hooks/plan.test.mjs
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, test } from "node:test";
import { fileURLToPath } from "node:url";

const SCRIPT = fileURLToPath(new URL("./plan.mjs", import.meta.url));
const PLAN = "docs/month-plan-2027-01.md";
const PLAN_TEXT = `# Month plan

**Goal:** a private beta.

## Where we stopped

Done: the ሜሮን answer. Next: question 12.

## Week 1 (28 Dec to 3 Jan)

| Task | State |

## Costs to confirm

Server price.
`;

let root;

function git(...args) {
  return execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
}

function write(path, text) {
  mkdirSync(join(root, path, ".."), { recursive: true });
  writeFileSync(join(root, path), text);
}

function commit(message) {
  git("add", "-A");
  git("commit", "-m", message);
}

function hook(event, fields = {}) {
  const output = execFileSync(process.execPath, [SCRIPT], {
    cwd: root,
    encoding: "utf8",
    env: { ...process.env, CLAUDE_PROJECT_DIR: root },
    input: JSON.stringify({ hook_event_name: event, cwd: root, ...fields }),
  });
  return output ? JSON.parse(output) : null;
}

const start = (source = "startup") => hook("SessionStart", { source }).hookSpecificOutput.additionalContext;
const stop = (fields = {}) => hook("Stop", { stop_hook_active: false, ...fields });

beforeEach(() => {
  // The space matters: the real project path has spaces too.
  root = mkdtempSync(join(tmpdir(), "plan hook "));
  git("init", "-q");
  git("config", "user.name", "Test");
  git("config", "user.email", "test@example.com");
  write(PLAN, PLAN_TEXT);
  write("backend/app/main.py", "print(1)\n");
  commit("Start.");
});

afterEach(() => rmSync(root, { recursive: true, force: true }));

test("a new session gets the progress parts of the plan and is told to report them", () => {
  const context = start();
  assert.match(context, /Done: the ሜሮን answer\. Next: question 12\./);
  assert.match(context, /## Week 1/);
  assert.doesNotMatch(context, /Server price/);
  assert.match(context, /Begin your first reply/);
  assert.match(context, /Start\./);
  assert.doesNotMatch(context, /out of date/);
});

test("after compaction the plan is shown again without asking for a report", () => {
  const context = start("compact");
  assert.match(context, /Next: question 12/);
  assert.doesNotMatch(context, /Begin your first reply/);
});

test("a plan without the usual headings is still shown", () => {
  write(PLAN, "# Plan\n\nOnly this line.\n");
  assert.match(start(), /Only this line\./);
});

test("the newest month plan is the one in use", () => {
  write("docs/month-plan-2027-02.md", "# February\n\n## Where we stopped\n\nFebruary work.\n");
  assert.match(start(), /February work\./);
});

test("finishing without any change is allowed", () => {
  assert.equal(stop(), null);
});

test("finishing after a code change asks for a plan update and names the file", () => {
  write("backend/app/main.py", "print(2)\n");
  const result = stop();
  assert.equal(result.decision, "block");
  assert.match(result.reason, /backend\/app\/main\.py/);
  assert.match(result.reason, /month-plan-2027-01\.md/);
});

test("a new file counts, and so does work that is already committed", () => {
  write("frontend/src/new.ts", "export {};\n");
  commit("Add a feature.");
  assert.match(stop().reason, /frontend\/src\/new\.ts/);
});

test("Claude is asked once for the same work, and the user is told if the plan stayed old", () => {
  write("backend/app/main.py", "print(2)\n");
  assert.equal(stop().decision, "block");
  const second = stop({ stop_hook_active: true });
  assert.equal(second.decision, undefined);
  assert.match(second.systemMessage, /not updated/);
  assert.equal(stop(), null);
  assert.match(start(), /out of date[\s\S]*backend\/app\/main\.py/);
});

test("updating the plan settles the work, also after a commit, until the next change", () => {
  write("backend/app/main.py", "print(2)\n");
  write(PLAN, PLAN_TEXT.replace("question 12", "question 13"));
  assert.equal(stop(), null);
  commit("Do question 12.");
  assert.equal(stop(), null);
  assert.doesNotMatch(start(), /out of date/);
  write("backend/app/main.py", "print(3)\n");
  assert.equal(stop().decision, "block");
});

test("other documents and Claude settings do not need a plan update", () => {
  write("docs/notes.md", "A note.\n");
  write(".claude/settings.json", "{}\n");
  assert.equal(stop(), null);
});

test("ignored files do not need a plan update", () => {
  write(".gitignore", ".env\n");
  write(PLAN, `${PLAN_TEXT}\nUpdated.\n`);
  stop();
  write(".env", "KEY=1\n");
  assert.equal(stop(), null);
});

test("plan mode is left alone, because Claude cannot edit files there", () => {
  write("backend/app/main.py", "print(2)\n");
  assert.equal(stop({ permission_mode: "plan" }), null);
});

test("a project without a month plan is left alone", () => {
  rmSync(join(root, PLAN));
  assert.equal(stop(), null);
  assert.equal(hook("SessionStart", { source: "startup" }), null);
});

test("what the user has staged stays exactly as it was", () => {
  write("backend/app/main.py", "print(2)\n");
  write("backend/app/other.py", "print(2)\n");
  git("add", "backend/app/other.py");
  const before = git("status", "--porcelain");
  stop();
  assert.equal(git("status", "--porcelain"), before);
});
