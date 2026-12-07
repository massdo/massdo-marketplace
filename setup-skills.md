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

First look for Massdo Skills in your app. If it is already there and comes from this
repository, keep it and add only what is missing. If it works, change nothing.

Otherwise take the first way your app supports:

1. Its own plugin system, when it reads one of these manifests or catalogs or can import
   the plugin format of another app.
2. The skills alone, each added the way your app expects.

Find the exact commands, files and formats in your app's built-in help and official
documentation. Move to the next way only when your app lacks the capability, never because
a download failed: report that failure instead.

If your app has no skills, Massdo Skills cannot be installed there: tell the user and change
nothing. If your app has skills but cannot be configured from this conversation, as in a web
app, give the user the steps to follow in its settings.

## Rules

- Install for the user's account, not for the current project.
- Install Massdo Skills only, not the other plugins of the repository.
- Keep everything already configured. If something else uses the name `massdo-skills` or the
  name of one of its skills, or if a step would replace or remove an existing entry, stop
  and ask the user.
- Follow the permissions of this session. When a step needs the user's approval, ask for it
  the way your app does. Do not change the permission settings to continue.
- Install the skills without running them. Most of them run only when the user asks.

## Check

Ask the app itself, not only the files you wrote:

- it lists every skill of `plugins/massdo-skills/skills`;
- it has no other plugin of this repository that was not there before. If one was added,
  remove it.

Some apps load a new plugin only in a new conversation. Say what you could not check, and
do not report it as working.

## Finish

Tell the user, in a few lines:

- what you installed and where, and how to remove it;
- what each skill does, in a few words, and how to call it in your app;
- to open a new conversation to use them.
