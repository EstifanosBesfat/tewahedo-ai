// Sends new commits to GitHub after every commit Claude makes (PostToolUse, see .claude/settings.json).
//
// The repository is public and its history can be read by anyone, so every new commit is checked
// first, not only the newest files. Nothing is sent when
//   - a file that .gitignore keeps on this computer was committed anyway, or
//   - a line looks like a key or a password, or holds a value from a .env file.
// It never forces a push and never sends the main branch. Keys are never shown, only the file name.
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

const COMMITS = /\bgit(?:\s+(?:-[Cc]\s+(?:"[^"]*"|'[^']*'|\S+)|--?[\w-]+(?:=\S+)?))*\s+commit\b/;
const MAIN = /^(main|master)$/;
const SECRET_NAME = /KEY|TOKEN|SECRET|PASSWORD|DATABASE_URL/;
const LOCAL_ADDRESS = /@(localhost|127\.0\.0\.1)\b/;
const SECRETS = [
  /\bAIza[\w-]{30,}/, // Google
  /\bAQ\.[\w-]{30,}/, // Google, newer
  /\bgsk_\w{20,}/, // Groq
  /\bsk-[\w-]{20,}/, // OpenAI, Anthropic
  /\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}/, // GitHub
  /\bhf_[A-Za-z0-9]{20,}/, // Hugging Face
  /-----BEGIN [A-Z ]*PRIVATE KEY-----/,
  /\b(?:postgres|postgresql|mysql|mongodb)(?:\+\w+)?:\/\/[^\s:@/]+:[^\s@]+@(?!localhost\b|127\.0\.0\.1\b)/,
];
const MAX_FILES = 10;

function git(root, args, options = {}) {
  return execFileSync("git", ["-C", root, "-c", "core.quotePath=false", ...args], {
    encoding: "utf8",
    maxBuffer: 512 * 1024 * 1024,
    stdio: ["pipe", "pipe", "ignore"],
    ...options,
  });
}

function attempt(action) {
  try {
    return action();
  } catch {
    return null;
  }
}

function secretValues(root) {
  const values = [];
  for (const file of [".env", "backend/.env", "frontend/.env"].map((name) => join(root, name)).filter(existsSync)) {
    for (const line of readFileSync(file, "utf8").split(/\r?\n/)) {
      const [, name, value] = line.match(/^\s*(?:export\s+)?(\w+)\s*=\s*["']?(.*?)["']?\s*$/) ?? [];
      if (name && SECRET_NAME.test(name) && value.length >= 12 && !LOCAL_ADDRESS.test(value)) values.push(value);
    }
  }
  return values;
}

function filesKeptHere(root, range) {
  const names = git(root, ["log", "--format=", "--name-only", "--no-renames", "--diff-filter=ACMT", "-c", "-z", ...range]);
  const paths = [...new Set(names.split(/[\0\n]/).filter(Boolean))];
  if (!paths.length) return [];
  // Git answers with an error code when no path is ignored.
  const ignored = attempt(() => git(root, ["check-ignore", "--no-index", "-z", "--stdin"], { input: paths.join("\0") }));
  return (ignored ?? "").split("\0").filter(Boolean);
}

function filesWithSecrets(root, range) {
  const values = secretValues(root);
  const patch = git(root, [
    ...["log", "--format=", "-p", "-c", "--unified=0", "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv"],
    ...["--src-prefix=a/", "--dst-prefix=b/", ...range],
  ]);
  const found = new Set();
  let file = "";
  for (const line of patch.split("\n")) {
    if (line.startsWith("+++ ")) file = line.slice(4).replace(/^b\//, "").trim();
    else if (/^ ?\+/.test(line) && (SECRETS.some((secret) => secret.test(line)) || values.some((v) => line.includes(v)))) {
      found.add(file);
    }
  }
  return [...found];
}

function list(files) {
  const shown = files.slice(0, MAX_FILES).map((file) => `- ${file}`);
  if (files.length > MAX_FILES) shown.push(`- and ${files.length - MAX_FILES} more`);
  return shown.join("\n");
}

function push(root) {
  const branch = attempt(() => git(root, ["symbolic-ref", "--short", "HEAD"]).trim());
  if (!branch || attempt(() => git(root, ["remote", "get-url", "origin"])) === null) return null;
  const range = ["HEAD", "--not", "--remotes=origin"];
  const count = Number(git(root, ["rev-list", "--count", ...range]));
  if (!count) return null;
  if (MAIN.test(branch)) return `Not sent to GitHub: the ${branch} branch is what visitors see first, so it is only sent by hand.`;

  const kept = filesKeptHere(root, range);
  const secrets = filesWithSecrets(root, range);
  if (kept.length || secrets.length) {
    const reasons = [];
    if (kept.length) reasons.push(`These files must stay on this computer (.gitignore):\n${list(kept)}`);
    if (secrets.length) reasons.push(`These files hold something that looks like a key or password:\n${list(secrets)}`);
    return (
      `Not sent to GitHub. ${reasons.join("\n")}\nDeleting them in a new commit is not enough, ` +
      "because the old commit would still show them."
    );
  }

  const ref = `refs/heads/${branch}`;
  const sent = spawnSync("git", ["-C", root, "push", "--set-upstream", "origin", `${ref}:${ref}`], {
    encoding: "utf8",
    timeout: 100_000,
    // Never wait for a sign-in window: nobody may be there to answer it.
    env: { ...process.env, GIT_TERMINAL_PROMPT: "0", GCM_INTERACTIVE: "never" },
  });
  if (sent.status === 0) return `Sent ${count} commit${count === 1 ? "" : "s"} to GitHub (${branch}).`;
  const reason = (sent.stderr || sent.error?.message || "no answer").replace(/\/\/[^@/\s]+@/g, "//").trim();
  return (
    `GitHub did not accept the push, or could not be reached. The commits are safe on this computer and go with ` +
    `the next commit. Git said:\n${reason.slice(-600)}`
  );
}

let message;
try {
  const input = JSON.parse(readFileSync(0, "utf8"));
  if (COMMITS.test(input.tool_input?.command ?? "")) {
    const folder = process.env.CLAUDE_PROJECT_DIR || input.cwd;
    const root = attempt(() => git(folder, ["rev-parse", "--show-toplevel"]).trim());
    if (root) message = push(root);
  }
} catch (error) {
  // Stay out of the way when something breaks, but say so: silence would look like success.
  message = `Not sent to GitHub: the push hook could not run (${error.message.split("\n")[0]}).`;
}
if (message) {
  process.stdout.write(
    JSON.stringify({ systemMessage: message, hookSpecificOutput: { hookEventName: "PostToolUse", additionalContext: message } }),
  );
}
