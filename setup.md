# Set up Nestor

These instructions are for you, the agent the user is talking to. Install Nestor in the
app you are running in, for this user, then help them sign in. You know your app better
than this page does: it says what to install and what must be true at the end, and you
find how. Speak to the user in their language.

## What you install

Nestor keeps the user's tasks, notes and projects. It is the plugin in `plugins/nestor`
of the public GitHub repository `massdo/massdo-marketplace`, on the `main` branch:

- **Skills**: each folder of `plugins/nestor/skills` is one skill, a `SKILL.md` and the
  files next to it. Install every folder whole.
- **One remote MCP server**, over HTTP, with OAuth sign-in. Its name and URL are in
  `plugins/nestor/mcp.json`, at
  https://raw.githubusercontent.com/massdo/massdo-marketplace/main/plugins/nestor/mcp.json.
  There is no key to create and nothing to run locally.

The same folder holds plugin manifests for several apps, and the root of the repository
holds marketplace catalogs. Read these files from the repository: do not guess their
content.

## Choose how

First look for Nestor in your app. If it is already there and comes from this repository
or this server, keep it and add only what is missing. If it works, change nothing.

Otherwise take the first way your app supports:

1. Its own plugin system, when it reads one of these manifests or catalogs or can import
   the plugin format of another app.
2. The skills and the MCP server, each added the way your app expects.
3. The MCP server alone, when your app has no skills.

Find the exact commands, files and formats in your app's built-in help and official
documentation. Move to the next way only when your app lacks the capability, never
because a download or a sign-in failed: report that failure instead.

If your app cannot be configured from this conversation, as in a web app, give the user
the steps to follow in its settings, with the server URL to paste.

## Rules

- Install for the user's account, not for the current project.
- Install Nestor only, not the other plugins of the repository.
- Keep everything already configured. If something else uses the name `nestor`, or if a
  step would replace or remove an existing entry, stop and ask the user.
- Follow the permissions of this session. When a step needs the user's approval, ask for it
  the way your app does. Do not change the permission settings to continue.
- Never ask for a password, a code or a token in the conversation, and never read or copy
  the ones your app stores.

## Sign in

The user signs in to Nestor in their own browser. Tell them before it opens. Start the
sign-in with your app's command if it has one and wait for it to finish; otherwise tell
the user exactly where to click in the app.

## Check

Ask the app itself, not only the files you wrote:

- it lists the Nestor skills, if you installed them;
- it reaches the Nestor server and reports it as signed in;
- it has no other plugin of this repository that was not there before. If one was added,
  remove it.

Some apps load a new plugin only in a new conversation. Say what you could not check, and
do not report it as working.

## Finish

Tell the user, in a few lines:

- what you installed and where, and how to remove it;
- what is left for them to do, if anything. If the sign-in is not done, end with that
  step and say that the connection is still to be checked;
- once signed in, to open a new conversation and type `Show my tasks.`
