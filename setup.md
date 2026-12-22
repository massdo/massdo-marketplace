# Set up Nestor

These instructions are for you, the agent the user is talking to. Install Nestor in the
app you are running in, for this user, then help them sign in. This page says what to
install and what must be true at the end; check your app's built-in help and official
documentation to find how instead of guessing from memory. Speak to the user in their
language.

## What you install

Nestor keeps the user's tasks, notes and projects. It is the plugin in `plugins/nestor`
of the public GitHub repository `massdo/massdo-marketplace`, on the `main` branch:

- **Skills**: each folder of `plugins/nestor/skills` is one skill, a `SKILL.md` and the
  files next to it. Install every folder whole.
- **One remote MCP server**, over HTTP, with OAuth sign-in. Its name and URL are in
  `plugins/nestor/mcp.json`, fetched raw without summarizing from:
  https://raw.githubusercontent.com/massdo/massdo-marketplace/main/plugins/nestor/mcp.json
  There is no key to create and nothing to run locally.

The same folder holds plugin manifests for several apps, and the root of the repository
holds marketplace catalogs. Read these files from the repository: do not guess their
content.

## Choose how

Before making any change, inventory every plugin already present in your app, noting its
identity, scope (user account or current project) and source when shown. Treat anything
present after this run that was absent before as added by this run, regardless of the
source label your app displays. When your app allows cloud-synced entries to coexist with
(or be shadowed by) a local user-account installation, exclude cloud-synced entries from
installation-status and collision checks right from this inventory—even when no local
installation exists yet: do not treat a synced entry as already installed, incomplete, or
conflicting, never remove it, and verify the local user-account entry you installed rather
than the synced one.

Look for Nestor for the user's account:

- If it is already installed for the user's account from this repository or server and
  works, change nothing.
- If it is already installed for the user's account but disabled, enable it.
- If it is already there for the user's account but incomplete, keep it and add only what
  is missing.
- If Nestor is installed only for the current project, do not treat that as a working
  user-account installation and never edit project files. Proceed with the user-account
  installation only if your app allows both scopes to coexist without replacing or breaking
  the project entry; otherwise stop and ask the user.

Otherwise take the first way your app supports:

1. Its own plugin system, when it reads one of these manifests or catalogs or can import
   the plugin format of another app. The repository root is a catalog of several plugins,
   not a plugin: registering it as a catalog and installing Nestor from it is fine, but
   never hand the root to a command that installs what it finds. Give that command the
   `plugins/nestor` folder alone, by its address inside the repository if your app accepts
   one, otherwise from a copy made as the rules below allow. If the plugin system installs
   only part of the plugin (for instance the skills without registering the MCP server),
   keep the plugin and add only the missing part the way your app expects.
2. The skills and the MCP server, each added the way your app expects.
3. The MCP server alone, when your app has no skills.

Find the exact commands, files and formats in your app's built-in help and official
documentation. Move to the next way only when your app lacks the capability, never
because a download or a sign-in failed: report that failure instead.

If your app cannot be configured from this conversation, for instance because it cannot
run commands on the user's computer, first check in your app's documentation whether the
same app has a mode that can, such as a coding agent that works on the user's computer.
If it has one, offer these two choices in this order and let the user pick. For each one,
say where Nestor will be available and what it leaves out, if anything, such as the skills.
If you cannot confirm that a choice makes Nestor available in conversations like this one,
say so instead of guessing.

1. That mode, which installs Nestor by itself: give its exact name and how to open it, and
   say that it needs the app installed on the user's computer. Ask the user to paste there
   the prompt they gave you, and repeat that prompt in full so that they can copy it.
2. The app's settings: give the steps to follow, with the server URL to paste.

If there is no such mode, as in a web app, or if you cannot confirm that there is one, give
the steps of the second choice directly.

## Rules

- Install for the user's account, not for the current project. Do not clone, create or
  leave files in the current working directory or project. If you need a temporary download
  or clone, use a temporary folder and delete it after copying. If your app requires a
  persistent local folder, place it inside your app's user configuration area, never in a
  temporary folder or the current project.
- Install Nestor only, not the other plugins of the repository.
- Keep everything already configured. If something else uses the name `nestor`, if a
  marketplace named `massdo-marketplace` points to another source, if an existing
  third-party skill already uses the name of a skill you are about to install in a shared
  space, or if a step would replace or remove an existing entry, stop and ask the user
  (ignoring cloud-synced entries when your app allows them to coexist with a local
  user-account installation).
- Follow the permissions of this session. When a step needs the user's approval,
  including network access, ask for it the way your app does. Do not change the permission
  settings to continue.
- Install the skills without running them, and do not read or modify the user's journal to
  verify the connection.
- Never ask for a password, a code or a token in the conversation, never read or copy the
  ones your app stores, and never repeat any code, token or callback URL printed on stdout
  by a sign-in command.

## Sign in

Check the Nestor server's authentication status first:

- If Nestor is explicitly reported as signed in, skip sign-in. A static configuration
  label that only says the server uses OAuth, without confirming an active signed-in
  session, does not prove Nestor is signed in.
- Start sign-in when your app explicitly reports that Nestor is not signed in or needs
  authentication. Tell the user before opening their browser, run your app's sign-in
  command if it has one, and wait for it to finish; otherwise tell the user exactly where
  to click in the app.
- If your app reports the server as configured and enabled with OAuth, but does not tell
  you whether a session is active, offer to run sign-in (or tell the user where to sign
  in) and start it only if the user accepts; if they decline or there is no interactive
  session, report the connection as still to be checked.
- If sign-in fails because there is no interactive terminal or local browser, because it
  times out, or because the app requires a reload first, do not fall back to another
  install method: tell the user the exact command to run or where to click, and report the
  connection as still to be checked.
- If sign-in succeeds but Nestor's tools still ask for authentication, ask the user to
  restart the app once, type `Show my tasks.` in a new conversation, and come back to this
  one if the tools still ask for it. In that case, or if the user tells you that they
  already signed in and restarted the app and that the tools still ask for it, do not start
  sign-in again, whatever the app reports, and do not remove anything: the app may not pass
  the sign-in to its conversations. Tell the user so, and offer the other places to try, if
  they exist: the app's command line version, when it shares this configuration, or its web
  version, with the server URL to add in its settings. Report the connection as still to be
  checked. This does not apply when Nestor's tools already worked in this app and stopped
  later: then start sign-in once, as said above.
- If the status is otherwise undetermined (for instance because the app must reload first,
  the server is unreachable, or the status cannot be read), do not trigger OAuth
  automatically and do not fall back to another install method: tell the user what step is
  needed and report the connection as still to be checked.

## Check

Ask the app itself, not only the files you wrote, without reading or modifying the user's
journal:

- it lists the Nestor skills for the user's account, if you installed them;
- it reaches the Nestor server for the user's account and confirms an active signed-in
  session on the local user-account installation (not a cloud-synced or project-level
  entry; when a project-level installation also exists, verify the user-account scope
  explicitly or from outside the project so the project entry cannot mask it);
- comparing your before-and-after inventories by plugin identity and scope, no other
  plugin was added at user scope, regardless of the source label your app displays. Remove
  only additions introduced by this installation; never remove pre-existing plugins,
  project-scoped entries, or unrelated entries.

Some apps load a new plugin only in a new conversation or after a reload. Say what you
could not check, and do not report it as working.

## Finish

Tell the user, in a few lines:

- what you installed and where, and how to remove it;
- what is left for them to do, if anything. If the sign-in is not done or the status could
  not be checked, end with that step and say that the connection is still to be checked;
- once signed in, to open a new conversation and type `Show my tasks.`
