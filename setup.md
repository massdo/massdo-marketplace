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

Before making any change, inventory the plugins already present in your app, noting each
entry's identity, source and scope (user account or current project), so you know which
plugins from `massdo/massdo-marketplace` were already installed before this run.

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
   the plugin format of another app. If the plugin system installs only part of the plugin
   (for instance the skills without registering the MCP server), keep the plugin and add
   only the missing part the way your app expects.
2. The skills and the MCP server, each added the way your app expects.
3. The MCP server alone, when your app has no skills.

Find the exact commands, files and formats in your app's built-in help and official
documentation. Move to the next way only when your app lacks the capability, never
because a download or a sign-in failed: report that failure instead.

If your app cannot be configured from this conversation, as in a web app, give the user
the steps to follow in its settings, with the server URL to paste.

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
  space, or if a step would replace or remove an existing entry, stop and ask the user.
- Follow the permissions of this session. When a step needs the user's approval, ask for it
  the way your app does. Do not change the permission settings to continue.
- Install the skills without running them, and do not read or modify the user's journal to
  verify the connection.
- Never ask for a password, a code or a token in the conversation, never read or copy the
  ones your app stores, and never repeat any code, token or callback URL printed on stdout
  by a sign-in command.

## Sign in

Check the Nestor server's authentication status first:

- If Nestor is already signed in, skip sign-in.
- Start sign-in only when your app explicitly reports that Nestor is not signed in or needs
  authentication. Tell the user before opening their browser, run your app's sign-in
  command if it has one, and wait for it to finish; otherwise tell the user exactly where
  to click in the app.
- If sign-in fails because there is no interactive terminal or local browser, because it
  times out, or because the app requires a reload first, do not fall back to another
  install method: tell the user the exact command to run or where to click, and report the
  connection as still to be checked.
- If the status is undetermined (for instance because the app must reload first, the server
  is unreachable, or the status cannot be read), do not trigger OAuth automatically and do
  not fall back to another install method: tell the user what step is needed and report the
  connection as still to be checked.

## Check

Ask the app itself, not only the files you wrote, without reading or modifying the user's
journal:

- it lists the Nestor skills for the user's account, if you installed them;
- it reaches the Nestor server for the user's account and reports it as signed in (when a
  project-level installation also exists, verify the user-account scope explicitly or from
  outside the project so the project entry cannot mask it);
- comparing your before-and-after inventories by plugin identity, source and scope, no
  other plugin from `massdo/massdo-marketplace` was added at user scope. Remove only
  additions introduced by this installation; never remove pre-existing plugins,
  project-scoped entries, or entries from another source.

Some apps load a new plugin only in a new conversation or after a reload. Say what you
could not check, and do not report it as working.

## Finish

Tell the user, in a few lines:

- what you installed and where, and how to remove it;
- what is left for them to do, if anything. If the sign-in is not done or the status could
  not be checked, end with that step and say that the connection is still to be checked;
- once signed in, to open a new conversation and type `Show my tasks.`
