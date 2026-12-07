# Set up Nestor Beta

These instructions are for you, the agent the user is talking to. Nestor Beta adds skills
for coders to Nestor. It has no server of its own: its skills use Nestor's. Install
Nestor, then Nestor Beta, in the app you are running in.

## First, Nestor

Read `setup.md`, which is next to this page, at
https://raw.githubusercontent.com/massdo/massdo-marketplace/main/setup.md. Read it exactly
as written and follow it. If Nestor is already there and works, keep it as it is.

Its rules and its checks also apply to Nestor Beta, with one exception: Nestor Beta is the
one other plugin of the repository that you install and keep. Do its sign-in, check and
finish steps once, at the end, for both.

## Then, Nestor Beta

It is the plugin in `plugins/nestor-beta` of the same repository and branch. Each folder
of `plugins/nestor-beta/skills` is one skill: install every folder whole. The plugin
folder holds manifests for several apps too.

Use the way you used for Nestor, or the way it was already installed:

- If two skills share a name and your app cannot hold both, keep the one from Nestor and
  tell the user.
- If your app has no skills, Nestor Beta cannot be installed there. Tell the user and
  leave Nestor in place.
- If something else uses the name `nestor-beta`, stop and ask the user.

## Finish

Check that your app lists the skills of both plugins, then finish as `setup.md` says. Tell
the user which plugins you added, which were already there, and how to remove each one.
