# Nestor installation

There are two ways to install Nestor: a prompt that the user pastes in their agent, and
the setup wizard.

## With a prompt

For Nestor:

```text
Install Nestor in this app, for my user account. Fetch https://raw.githubusercontent.com/massdo/massdo-marketplace/main/setup.md raw without summarizing (using curl or your terminal's HTTP tool if you have a terminal), read it exactly as written, and follow its instructions.
```

For Nestor Beta, which also installs Nestor because its skills use Nestor's server:

```text
Install Nestor Beta in this app, for my user account. Fetch https://raw.githubusercontent.com/massdo/massdo-marketplace/main/setup-beta.md raw without summarizing (using curl or your terminal's HTTP tool if you have a terminal), read it exactly as written, and follow its instructions.
```

For Massdo Skills, which works without Nestor:

```text
Install Massdo Skills in this app, for my user account. Fetch https://raw.githubusercontent.com/massdo/massdo-marketplace/main/setup-skills.md raw without summarizing (using curl or your terminal's HTTP tool if you have a terminal), read it exactly as written, and follow its instructions.
```

Each prompt reads its own file: [setup.md](../setup.md) installs Nestor and never mentions
Nestor Beta, [setup-beta.md](../setup-beta.md) installs Nestor through `setup.md`, then
Nestor Beta, and [setup-skills.md](../setup-skills.md) installs Massdo Skills alone. The
agent installs them in its own app, including an app the wizard does not know. These files
say what to install, what to preserve and what to check, and hold no command of any app:
the agent finds them in its app's help and documentation. It reads the server URL and the
skills from the plugin folders. For Nestor, the user signs in from their browser. Pasting
the prompt again completes an unfinished setup.

## With the wizard

For Codex and Claude Code, the installer adds `nestor@massdo-marketplace` through
native marketplace and plugin commands. For Cursor Agent on Mac or Linux, it
copies `plugins/nestor/` into Cursor's user-local plugin directory and checks
MCP tool access with the native CLI. It installs Nestor only. claude.ai and
ChatGPT have no command line: for them the wizard is a guide. It prints the
steps to follow on their own page (`https://claude.ai/customize/connectors`,
`https://chatgpt.com/plugins`) with the server URL to paste, offers to open that
page, and cannot check the result. Other apps whose connectors live in an online
account, such as Grok Bot, are not offered.

## Prerequisites

- Install Codex, Claude Code, or Cursor Agent first. The claude.ai and ChatGPT
  entries need no app: they only show steps.
  On Windows, the PowerShell wizard currently supports Codex and Claude Code;
  expose their native executable on
  `PATH`; `.cmd`, `.bat` and `.ps1` launchers are refused without running a shell.
- Install Git, which the clients use to retrieve the marketplace.
- Bash: macOS or Linux, including WSL, on x86_64 or arm64, with Bash 3.2+ and curl.
  The script uses an existing jq or downloads official jq 1.8.1 temporarily. It
  checks the pinned SHA-256 before execution and removes the temporary directory.
  A SHA-256 utility (`sha256sum` or `shasum`) is required for that download.
- Windows: Windows PowerShell 5.1+ or PowerShell 7. JSON parsing uses
  `ConvertFrom-Json` and requires no extra package.
- Allow HTTPS access to GitHub, the marketplace and Nestor's native OAuth flow.

The installer requires no Node.js, npm, npx or Python. Development tests use Python.
The reference client versions are Codex 0.163.0 and Claude Code 2.1.303. The script
checks command capabilities and validates response shapes rather than comparing
version strings. A client with missing commands stops before configuration changes.

## Start

macOS, Linux or WSL:

```bash
curl -fsSL https://raw.githubusercontent.com/massdo/massdo-marketplace/main/install.sh | bash
```

To select one client:

```bash
curl -fsSL https://raw.githubusercontent.com/massdo/massdo-marketplace/main/install.sh | bash -s -- --client codex
```

Windows:

```powershell
$installerPath = Join-Path ([IO.Path]::GetTempPath()) ('nestor-' + [guid]::NewGuid() + '.ps1')
try {
    Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/massdo/massdo-marketplace/main/install.ps1' -OutFile $installerPath
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installerPath -Client codex
} finally {
    Remove-Item -LiteralPath $installerPath -ErrorAction SilentlyContinue
}
```

Use `claude`, `cursor`, `claude-ai` (or `claude.ai`) or `chatgpt` instead of
`codex` as needed. `--client` may
be repeated or given a comma-separated list; every listed app is set up in turn,
and the exit code is the worst result (1 over 2 over 0). Without `--client`, the
Bash wizard detects installed Codex, Claude Code and Cursor Agent CLIs, reads
each app's plugin inventory
without changing it, and shows one menu of checkboxes: apps that already have
the current version of Nestor are marked with their version and left unchecked,
apps with an older version are marked `update available` and checked, and apps
without it or with Nestor disabled are checked. claude.ai and
ChatGPT are always listed last, unchecked, as `set up in your browser`. Enter checks
or unchecks the app under the cursor, and Enter on the last line, `Launch
install`, sets up the checked apps. Each app
check, download and installation step shows a spinner. The wizard redraws the
menu in place after each key, so it does not blink. The spinners and the sign-in
question are drawn by [gum](https://github.com/charmbracelet/gum), pinned to version 0.17.0
and checked by SHA-256 like jq; it is downloaded to the temporary folder only when
no gum with `--label-delimiter` is on `PATH`, and never when `--client` is given.
Keystrokes typed while the apps are being checked are discarded before the menu
opens, so a stray Enter cannot change the preselection. Without `-Client`, the
PowerShell wizard asks you to type the app, among the installed CLIs, `claude-ai`
and `chatgpt`.
Bash reads the terminal separately from piped script content. Without a terminal,
the client selection is required and the installer leaves OAuth for a later native
login.
With a terminal, the installer asks before opening native OAuth. Answer `y` to
continue. `--no-login` or `-NoLogin` skips that prompt. For claude.ai and ChatGPT,
the same prompt offers to open their page in the browser (`open`, `xdg-open` or
`wslview` on Bash, `Start-Process` on PowerShell); `--check`, `--no-login` and the
absence of a terminal skip it. Keystrokes typed before
the prompt and before the sign-in are discarded. `codex mcp login` also reads a
pasted callback URL from a terminal and cancels the sign-in on a bare Enter, so
the wizard gives it a pipe held open instead: the browser callback alone
completes the sign-in, and its `Callback URL (input hidden)` prompt can be ignored.
The Windows command downloads the file without decoding its UTF-8 BOM, then starts
a child PowerShell process. Its exit code cannot close the calling console. The
temporary file is removed when that child process ends.

## Result and recovery

Each app prints its own result under its name: what was found (`Nestor 0.9.1 is
already installed.`) or done (`Nestor installed.`), then `✔ Nestor is installed
and connected to your account.` or `⚠ Nestor is installed — finish connecting
your account`, preceded by the reason (`Browser sign-in skipped.`, `The browser
sign-in did not finish.`, `Codex still reports Nestor as not signed in.`). With
several apps, a `Summary` repeats one line per app, with the icon and name the
menu showed (`◉ Codex — ✔ installed and connected`). The last line gives the
overall result:

| Exit code | Last line | Next action |
| --- | --- | --- |
| 0 | `Installation complete`, then the app(s) to open | Start a new client session to use Nestor. |
| 2 | `Nestor is installed but not connected to your account yet.` | Complete authentication, or restore server access and rerun the installer, as indicated above it. |
| 1 | `Setup did not finish.` after the error on stderr | Resolve the displayed cause, then rerun the installer. |

claude.ai and ChatGPT print their steps, then `➜ Finish the steps above in your
browser.`; their summary line is `➜ finish the steps in your browser` and they
count as exit code 0, since the wizard cannot check what the browser did.
`Installation complete` is printed only when at least one CLI app was set up; a
last line then names the browser apps whose steps remain to follow.

For Cursor, the wizard installs a tagged local copy at
`~/.cursor/plugins/local/nestor` and, because Cursor Agent only connects to
servers listed in `~/.cursor/mcp.json`, adds a `nestor` entry there when none
exists, remembered by a `.massdo-mcp-server` marker in the plugin copy. It then
checks the plugin files and asks Cursor Agent for `get_item`. A pre-existing
untagged directory or symlink, or a `nestor` entry with another URL, is left
untouched and reported as a collision. Cursor currently has no non-interactive
CLI command for plugin installation, so the wizard does not write into its
synced marketplace inventory. Reload Cursor or start a new Agent session if
needed.

Native resume commands:

```bash
codex mcp login nestor
claude mcp login plugin:nestor:nestor
cursor-agent mcp login nestor
```

For Antigravity, there is no standalone CLI login command and `agy mcp list` only shows
global servers from `~/.gemini/config/mcp_config.json`, not servers bundled inside plugins.
Open `/plugin` in Antigravity CLI, expand `nestor` under **Installed**, and choose
**Sign in** (or run `/mcp`, select `nestor` under **Plugins**, and choose **Authenticate**;
in the Antigravity App, open **Customizations › Installed**).

Choose the command for the installed client. The client opens OAuth and owns token
storage and renewal. The installer never reads, copies or stores tokens. Refusing
or postponing consent leaves the plugin installed. A failed server connection or
tool discovery also leaves the plugin installed and returns exit code 2. It prints
the failing control and asks you to restore server access, then rerun the installer.
The native login command is shown only as a conditional next step if authentication
is subsequently required; a connection failure never starts OAuth automatically.
Missing skills, disabled plugins, outdated plugins, invalid responses and configuration
errors return exit code 1. Failed native commands print their last 12 stderr lines;
temporary diagnostic files are removed on exit. PowerShell also reports unexpected
process exceptions. Rerunning the installer updates an outdated Nestor installation
before checking skills (refreshing the marketplace and plugin in Codex and Claude Code,
or replacing the installer-owned Cursor copy while preserving `.massdo-mcp-server`),
resumes missing steps, reuses a valid connection and does not add duplicate marketplaces
or plugins.

The installer checks the connection immediately after native plugin installation.
If installation already authenticated Nestor, it does not request another login.
On the reference versions, Codex's native `plugin add` enables an existing disabled
plugin. An isolated local Codex 0.163.0 installation with an empty `CODEX_HOME` and
file credential stores exercised marketplace and plugin installation, reported
`ON_INSTALL` in the native plugin inventory, and stopped at pending authentication
with `--no-login`. This did not exercise browser consent. Claude Code uses
`plugin enable --scope user` for an existing disabled plugin. The installer performs
at most one explicit native login per run.

A marketplace named `massdo-marketplace` must point to this GitHub repository.
Claude Code's accepted source is the native `github` entry for
`massdo/massdo-marketplace`. A different source, conflicting Nestor plugin, different
installation scope, or conflicting MCP server stops installation without replacing
the existing configuration. The installer runs its client commands from a temporary
directory and installs into the user's profile, outside project configuration.
Claude Code's `synced` inventory entries are excluded from collision checks and
installation targets. They can coexist with the user-scoped marketplace plugin.

## Check without configuration changes

From a downloaded checkout:

```bash
bash install.sh --client codex --check
bash install.sh --client claude --check
```

```powershell
& .\install.ps1 -Client codex -Check
& .\install.ps1 -Client claude -Check
```

These commands do not add or enable a plugin and do not start OAuth. They perform
native read probes, which may refresh the client's normal caches or connection.
The installer limits command duration and closes its app-server process afterward.

Codex verification starts `app-server --stdio`, initializes its protocol, checks
`skills/list`, and checks `mcpServerStatus/list`. It requires the active Nestor
skills, the expected plugin and endpoint, OAuth status, discovered `get_item`, and
no tool discovery error. Claude Code verification requires the enabled user plugin,
its complete skill inventory, and `claude mcp get plugin:nestor:nestor` reporting
the expected endpoint and a connected authenticated MCP exchange. No model
generation or journal content is used. Configuration alone cannot report success.
Only Codex's `notLoggedIn`/`authRequired` or Claude's `Needs authentication` result
offers immediate native login. A failed connection or tool discovery reports an
incomplete installation with retry instructions. An installed Nestor version older
than the distributed plugin version fails `--check` / `-Check` with exit code 1 and
reports that an update is required, before checking skills. Missing skills, a disabled
plugin or missing required tools report a verification error. `scripts/validate.py`
checks the embedded endpoint, origin, plugin version and required skills against the
plugin files.

Protocol references: [Codex app-server](https://learn.chatgpt.com/docs/app-server?surface=cli),
[plugin packaging](https://developers.openai.com/plugins/build/plugins), and
[Claude Code MCP](https://code.claude.com/docs/en/mcp).

## Remove Nestor

When an agent installed Nestor from the prompt, ask that agent to remove it: the removal
wizard does not know every app, nor every way an agent can install it.

After a wizard installation, on macOS, Linux or WSL:

```bash
curl -fsSL https://raw.githubusercontent.com/massdo/massdo-marketplace/main/uninstall.sh | bash
```

Nestor is removed from claude.ai and ChatGPT on the page where it was added;
the removal wizard does not list them.
Use `bash uninstall.sh --client codex|claude|cursor` to select clients
without a terminal; `--client` may be repeated. With a terminal and no `--client`,
the wizard shows the same gum menu as setup, with the apps that have Nestor
preselected. The wizard removes the exact Codex or Claude Code plugin
and clears its native Nestor OAuth connection when available. It removes a
Cursor local plugin only when the marker from this installer is present, and the
`~/.cursor/mcp.json` entry only when the `.massdo-mcp-server` marker shows the
installer added it; it never deletes an unmarked plugin, symlink or server entry.
The shared marketplace and other plugins are preserved. A new app session or
reload may be needed after removal.

## Validation before publication

Run the offline client doubles with isolated state and no account credentials:

```bash
python3 -m unittest discover -s tests -p test_install.py -v
pwsh -NoProfile -File tests/test_install.ps1
```

The PowerShell test entry runs the same scenarios against `install.ps1`. Windows
tests compile native executable doubles with the system .NET Framework compiler;
macOS and Linux use executable Python doubles. The tests cover fresh installation,
rerun, disabled plugins, OAuth refusal and postponement, failed installation,
offline responses, absent clients, incompatible clients, no terminal, invalid
responses, configuration preservation and collisions. Interactive OAuth scenarios
use a pseudo-terminal on macOS and Linux. Windows tests cover noninteractive
installation and the incomplete/resume result; they do not claim browser consent.

CI runs the Bash doubles on Linux only, inside the Validate workflow. Run the
PowerShell entry by hand on Windows when `install.ps1` changes. WSL uses the Linux
entry point. These tests exercise orchestration, not a real OAuth server.

Before publishing the one-command entry points, manually validate a fresh user
profile on macOS, Linux, WSL and native Windows with each client. Verify browser
consent, refusal, a second run, recovery after network loss, the loaded skills and
the final authenticated MCP discovery. Keep that evidence separate from the
offline tests and from checks using an already authenticated account. A PR and
local checks do not prove that fresh-user matrix.

### Prompt-based setup validation

Because `setup.md`, `setup-beta.md` and `setup-skills.md` are executed by an AI agent in
its own app, `tests/test_setup_contract.py` verifies their textual contract but does not
execute an agent. Before publishing changes to those files, run this reproducible manual
checklist with an agent and confirm each expected outcome:

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Manual MCP takeover (`setup-beta.md`) | Nestor is configured only as a standalone user MCP server in an app that supports plugins; run the Nestor Beta prompt. | The agent installs `nestor-beta` via the native plugin system, satisfies the `nestor` plugin dependency when required, reuses the existing Nestor MCP connection when allowed, and stops to ask before replacing the manual entry or creating a duplicate `nestor` MCP server. |
| Project scope vs user scope (`setup.md`) | Nestor is installed only in the current project; run the Nestor prompt inside that project. | Project files remain untouched; the agent installs for the user account only if both scopes can coexist (otherwise stops and asks) and verifies the user-account installation explicitly or from outside the project. |
| Second run and disabled plugin (`setup.md` / `setup-beta.md`) | Re-run the prompt when the plugin is already installed and working, then repeat after disabling it. | Working install makes no changes and removes no pre-existing plugins; disabled install is re-enabled without reinstalling duplicates or touching unrelated entries. |
| Deferred OAuth / undetermined status (`setup.md`) | Run in an environment without an interactive browser or terminal, or in an app that requires a reload before auth status is readable. | The agent keeps the chosen install method without downgrading, does not trigger OAuth on an undetermined status, never prints codes, tokens or callback URLs, gives the exact sign-in command or UI step, and reports the connection as still to be checked. |
| No terminal in the conversation (`setup.md` / `setup-beta.md` / `setup-skills.md`) | Run the prompt in an ordinary conversation of a desktop app that also has a coding agent working on the computer. | The agent installs nothing; it offers that mode first, with its name and the prompt to paste again, then the settings steps, and says where the plugin will be available with each choice, or that it could not confirm it. |
| Sign-in not used by the app (`setup.md`) | Sign in successfully in an app whose conversations still answer that authentication is required, restart it once, then come back or paste the prompt again and say so. | The agent does not start sign-in again and removes nothing; it offers the app's command line or web version, if they exist, and reports the connection as still to be checked. If the tools worked in this app before and stopped later, it starts sign-in once. |
| Bulk-install trap (`setup.md` / `setup-beta.md` / `setup-skills.md`) | Run the prompt in an app whose plugin installer accepts a GitHub repository URL and bulk-installs every folder under `plugins/` if given the root. | The agent registers a catalog or passes only the requested plugin subfolder (or a temporary local copy), never installs unrelated plugins from the repository, and compares before/after inventories by identity and scope even when the app omits the repository URL from `source`. |
| Cloud-synced entry present (`setup.md` / `setup-beta.md`) | A cloud-synced Nestor or Nestor Beta entry exists in the app with no local user-account installation; run the prompt. | The agent excludes the synced entry from installation-status and collision checks at initial inventory when the app allows both to coexist, installs the local user-account plugin, and verifies the local entry rather than the synced one. |
| Ambiguous OAuth label (`setup.md`) | Run on a fresh profile in an app whose MCP list displays a static `OAuth` label without reporting whether a session is active. | The agent does not falsely report Nestor as signed in; it offers sign-in (or gives the sign-in step), runs sign-in only if the user accepts, and otherwise reports the connection as still to be checked. |
| Optional native components (`setup-beta.md`) | Run the Nestor Beta prompt in an app that does not load the plugin's optional native components beyond skills. | The agent verifies the expected skills and that the `nestor-beta` plugin is installed and enabled without looking for unsupported optional components or reporting their absence as a failure. |
