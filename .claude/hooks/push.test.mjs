// Run with: node --test .claude/hooks/push.test.mjs
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, test } from "node:test";
import { fileURLToPath } from "node:url";

const SCRIPT = fileURLToPath(new URL("./push.mjs", import.meta.url));
// Put together here, so this file does not look like it holds a real key.
const GOOGLE_KEY = "AIza" + "Sy0123456789abcdefghijklmnopqrstuvw";

let folder, root, online;

function git(...args) {
  return execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
}

function write(path, text) {
  mkdirSync(join(root, path, ".."), { recursive: true });
  writeFileSync(join(root, path), text);
}

function commit(message, ...force) {
  git("add", "-A");
  if (force.length) git("add", "-f", ...force);
  git("commit", "-m", message);
}

function hook(command = 'git commit -m "Work."') {
  const output = execFileSync(process.execPath, [SCRIPT], {
    cwd: root,
    encoding: "utf8",
    env: { ...process.env, CLAUDE_PROJECT_DIR: root },
    input: JSON.stringify({ hook_event_name: "PostToolUse", tool_name: "Bash", cwd: root, tool_input: { command } }),
  });
  return output ? JSON.parse(output) : null;
}

function onlineBranch(name) {
  try {
    return execFileSync("git", ["--git-dir", online, "rev-parse", "--verify", `refs/heads/${name}`], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    }).trim();
  } catch {
    return null;
  }
}

function assertHeldBack(result, reason) {
  assert.equal(onlineBranch("work"), null);
  assert.match(result.systemMessage, /Not sent to GitHub/);
  assert.match(result.systemMessage, reason);
  assert.equal(result.hookSpecificOutput.additionalContext, result.systemMessage);
}

beforeEach(() => {
  // The space matters: the real project path has spaces too.
  folder = mkdtempSync(join(tmpdir(), "push hook "));
  online = join(folder, "online.git");
  root = join(folder, "project");
  mkdirSync(root);
  execFileSync("git", ["init", "-q", "--bare", online]);
  git("init", "-q", "-b", "main");
  git("config", "user.name", "Test");
  git("config", "user.email", "test@example.com");
  git("remote", "add", "origin", online);
  write(".gitignore", ".env\n**/.env\nbackend/data/private/\nbackend/data/raw/*.pdf\n");
  write("backend/data/raw/old.pdf", "an old book\n");
  commit("Start.", "backend/data/raw/old.pdf");
  git("push", "-q", "origin", "main");
  git("switch", "-q", "-c", "work");
});

afterEach(() => rmSync(folder, { recursive: true, force: true }));

test("a commit goes to the same branch on GitHub, and Claude and the user are told", () => {
  write("backend/app/main.py", "print(1)\n");
  commit("Add the app.");
  const result = hook();
  assert.equal(onlineBranch("work"), git("rev-parse", "HEAD"));
  assert.match(result.systemMessage, /Sent 1 commit to GitHub \(work\)/);
  assert.equal(result.hookSpecificOutput.additionalContext, result.systemMessage);
});

test("commits that were waiting go along, and nothing is said when all is sent", () => {
  write("a.txt", "1\n");
  commit("One.");
  write("a.txt", "2\n");
  commit("Two.");
  assert.match(hook().systemMessage, /Sent 2 commits/);
  assert.equal(hook(), null);
});

test("only a command that commits sends anything", () => {
  write("a.txt", "1\n");
  commit("One.");
  for (const command of ["git status", "git log --oneline", "echo committed", "ls"]) assert.equal(hook(command), null);
  assert.equal(onlineBranch("work"), null);
});

test("a commit inside a longer command counts", () => {
  write("a.txt", "1\n");
  commit("One.");
  assert.match(hook('cd "a b" && git add -A && git -C "x y" commit -q -F - <<EOF\nOne.\nEOF').systemMessage, /Sent 1 commit/);
});

test("the main branch is never sent automatically", () => {
  git("switch", "-q", "main");
  const before = onlineBranch("main");
  write("a.txt", "1\n");
  commit("One.");
  assert.match(hook().systemMessage, /Not sent to GitHub[\s\S]*main/);
  assert.equal(onlineBranch("main"), before);
});

test("a file that .gitignore keeps on this computer holds everything back", () => {
  write("backend/data/private/real-questions.txt", "A person's question\n");
  commit("Questions.", "backend/data/private/real-questions.txt");
  const result = hook();
  assertHeldBack(result, /backend\/data\/private\/real-questions\.txt/);
  assert.doesNotMatch(result.systemMessage, /A person's question/);
});

test("the whole history is checked, because deleting a file later does not hide it", () => {
  write("backend/data/raw/new.pdf", "a new book\n");
  commit("Add a book.", "backend/data/raw/new.pdf");
  git("rm", "-q", "backend/data/raw/new.pdf");
  commit("Remove the book.");
  assertHeldBack(hook(), /backend\/data\/raw\/new\.pdf/);
});

test("an ignored file that is already online does not block new work", () => {
  write("a.txt", "1\n");
  commit("One.");
  assert.match(hook().systemMessage, /Sent 1 commit/);
});

test("a file name with Amharic letters is recognised", () => {
  write("backend/data/private/ጥያቄ.txt", "1\n");
  commit("Questions.", "backend/data/private/ጥያቄ.txt");
  assertHeldBack(hook(), /ጥያቄ\.txt/);
});

test("something that looks like a key holds the push back and is not shown", () => {
  write("notes.md", `key: ${GOOGLE_KEY}\n`);
  commit("Notes.");
  const result = hook();
  assertHeldBack(result, /notes\.md/);
  assert.ok(!result.systemMessage.includes(GOOGLE_KEY));
});

test("a key that was removed again still holds the push back", () => {
  write("notes.md", `key: ${GOOGLE_KEY}\n`);
  commit("Notes.");
  write("notes.md", "no key\n");
  commit("Remove the key.");
  assertHeldBack(hook(), /notes\.md/);
});

test("a database address with a password is held back, an example without one is not", () => {
  write("a.md", "postgresql://example/beta and postgresql://…\n");
  commit("Example.");
  assert.match(hook().systemMessage, /Sent 1 commit/);
  write("b.md", "postgresql://owner:" + "s3cretpassword@db.example.com/beta\n");
  commit("Address.");
  const sent = onlineBranch("work");
  assert.match(hook().systemMessage, /Not sent to GitHub[\s\S]*b\.md/);
  assert.equal(onlineBranch("work"), sent);
});

test("the values in .env are found wherever they were copied, whatever they look like", () => {
  write("backend/.env", 'GEMINI_API_KEY="plain-words-0123456789"\nGEMINI_MODEL=gemini-flash-lite-latest\n');
  write("a.py", 'MODEL = "gemini-flash-lite-latest"\n');
  commit("A model name is not a secret.");
  assert.match(hook().systemMessage, /Sent 1 commit/);
  write("b.py", 'KEY = "plain-words-0123456789"\n');
  commit("Oops.");
  const result = hook();
  assert.match(result.systemMessage, /Not sent to GitHub[\s\S]*b\.py/);
  assert.ok(!result.systemMessage.includes("plain-words"));
});

test("work on GitHub that is not here is never overwritten", () => {
  write("a.txt", "1\n");
  commit("One.");
  hook();
  const sent = onlineBranch("work");
  git("commit", "--amend", "-q", "-m", "Another one.");
  assert.match(hook().systemMessage, /GitHub did not accept/);
  assert.equal(onlineBranch("work"), sent);
});

test("no connection is reported, and the commit goes with the next one", () => {
  write("a.txt", "1\n");
  commit("One.");
  git("remote", "set-url", "origin", join(folder, "nowhere.git"));
  assert.match(hook().systemMessage, /GitHub did not accept/);
  git("remote", "set-url", "origin", online);
  write("a.txt", "2\n");
  commit("Two.");
  assert.match(hook().systemMessage, /Sent 2 commits/);
});

test("a project without GitHub is left alone", () => {
  git("remote", "remove", "origin");
  write("a.txt", "1\n");
  commit("One.");
  assert.equal(hook(), null);
});
