# Set up Massdo Skills

These instructions are for you, the agent the user is talking to. Install Massdo Skills in
the app you are running in, for this user. You know your app better than this page does:
it says what to install and what must be true at the end, and you find how. Speak to the
user in their language.

## What you install

Massdo Skills changes how an agent writes its replies, and reads or cleans text and code
on request. It is the plugin in `plugins/massdo-skills` of the public GitHub repository
`massdo/massdo-marketplace`, on the `main` branch.

Each folder of `plugins/massdo-skills/skills` is one skill, a `SKILL.md` and the files next
to it. Install every folder whole. There is no server, no account and no key.

The plugin folder also holds manifests for several apps, and the root of the repository
holds marketplace catalogs. Read these files from the repository: do not guess their
content.

## Choose how

Before making any change, inventory every plugin already present in your app, noting its
identity, scope (user account or current project) and source when shown. Treat anything
present after this run that was absent before as added by this run, regardless of the
source label your app displays.

First look for Massdo Skills in your app. If it is already there and comes from this
repository, keep it and add only what is missing. If it works, change nothing.

Otherwise take the first way your app supports:

1. Its own plugin system, when it reads one of these manifests or catalogs or can import
   the plugin format of another app. The repository root is a catalog of several plugins,
   not a plugin: registering it as a catalog and installing Massdo Skills from it is fine,
   but never hand the root to a command that installs what it finds. Give that command the
   `plugins/massdo-skills` folder alone, by its address inside the repository if your app
   accepts one, otherwise from a copy made as the rules below allow.
2. The skills alone, each added the way your app expects.

Find the exact commands, files and formats in your app's built-in help and official
documentation. Move to the next way only when your app lacks the capability, never because
a download failed: report that failure instead.

If your app has no skills, Massdo Skills cannot be installed there: tell the user and change
nothing.

If your app has skills but cannot be configured from this conversation, for instance because
it cannot run commands on the user's computer, first check in your app's documentation
whether the same app has a mode that can, such as a coding agent that works on the user's
computer. If it has one, offer these two choices in this order and let the user pick. For
each one, say where Massdo Skills will be available. If you cannot confirm that a choice
makes them available in conversations like this one, say so instead of guessing.

1. That mode, which installs Massdo Skills by itself: give its exact name and how to open
   it, and say that it needs the app installed on the user's computer. Ask the user to paste
   there the prompt they gave you, and repeat that prompt in full so that they can copy it.
2. The app's settings: give the steps to follow.

If there is no such mode, as in a web app, or if you cannot confirm that there is one, give
the steps of the second choice directly.

## Rules

- Install for the user's account, not for the current project. Do not clone, create or
  leave files in the current working directory or project. If you need a temporary download
  or clone, use a temporary folder and delete it after copying. If your app requires a
  persistent local folder, place it inside your app's user configuration area, never in a
  temporary folder or the current project.
- Install Massdo Skills only, not the other plugins of the repository.
- Keep everything already configured. If something else uses the name `massdo-skills` or the
  name of one of its skills, or if a step would replace or remove an existing entry, stop
  and ask the user.
- Follow the permissions of this session. When a step needs the user's approval,
  including network access, ask for it the way your app does. Do not change the permission
  settings to continue.
- Install the skills without running them. Most of them run only when the user asks.

## Check

Ask the app itself, not only the files you wrote:

- it lists every skill of `plugins/massdo-skills/skills`;
- comparing your before-and-after inventories by plugin identity and scope, no other plugin
  was added at user scope, regardless of the source label your app displays. Remove only
  additions introduced by this installation; never remove pre-existing plugins,
  project-scoped entries, or unrelated entries.

Some apps load a new plugin only in a new conversation. Say what you could not check, and
do not report it as working.

## Finish

Tell the user, in a few lines:

- what you installed and where, and how to remove it;
- what each skill does, in a few words, and how to call it in your app;
- to open a new conversation to use them.
