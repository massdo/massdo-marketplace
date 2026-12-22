# Set up Nestor Beta

These instructions are for you, the agent the user is talking to. Nestor Beta adds skills
and optional native plugin components for coders to Nestor. It has no server of its own:
its skills use Nestor's. Install Nestor, then Nestor Beta, in the app you are running in.

## First, Nestor

Read `setup.md`, which is next to this page, fetched raw and verbatim (in the same
un-summarized way as this page) from:
https://raw.githubusercontent.com/massdo/massdo-marketplace/main/setup.md
Follow it as written. Take the before-change inventory of every plugin already present in
your app (identity, scope, and source when shown) before modifying anything, applying
`setup.md`'s initial-inventory exclusion for cloud-synced entries whenever your app allows
them to coexist with a local user-account installation (even when no local installation
exists yet). If Nestor is already installed for the user's account and works, keep it as
it is.

Its rules and its checks also apply to Nestor Beta, with one exception: Nestor Beta is the
one other plugin of the repository that you install and keep. Do its sign-in, check and
finish steps once, at the end, for both. If `setup.md` makes you offer two choices because
your app cannot be configured from this conversation, say for each one whether it also
installs Nestor Beta.

## Then, Nestor Beta

It is the plugin in `plugins/nestor-beta` of the same repository and branch. Each folder
of `plugins/nestor-beta/skills` is one skill: install every folder whole, without running
the skills. The plugin folder also holds manifests for several apps and can include
optional native plugin components beyond skills, so prefer your app's native plugin system
whenever it supports it. As in `setup.md`, never hand the repository root to a command
that installs what it finds: register the root as a catalog if your app uses catalogs, or
pass `plugins/nestor-beta` alone.

First check whether `nestor-beta` is already present for the user's account (excluding any
cloud-synced entry when your app allows it to coexist with a local user-account
installation):

- If it is already installed for the user's account from this repository and works, change
  nothing.
- If it is already installed for the user's account but disabled, enable it.
- If it is incomplete, keep it and add only what is missing.
- If `nestor-beta` is installed only for the current project, do not edit project files and
  install for the user's account only if both scopes can coexist without conflict;
  otherwise stop and ask the user.

Otherwise choose how to install Nestor Beta:

- If your app has no skills, Nestor Beta cannot be installed there: tell the user that
  only Nestor can be used in this app, and leave any Nestor setup untouched without
  claiming anything was installed if nothing was added.
- If Nestor was installed with your app's plugin system or as skills plus MCP server, use
  that same way for Nestor Beta.
- If Nestor was previously configured only as a standalone MCP server in an app that
  supports plugins or skills, prefer your app's native plugin system for Nestor Beta when
  supported (otherwise add the skills the way your app expects). If the native manifest
  requires the `nestor` plugin as a dependency, install the `nestor` plugin too so that
  dependency is satisfied; reuse the existing Nestor MCP connection when your app allows
  it, and stop to ask the user before replacing or removing the manual entry or if adding
  the plugin would create a duplicate `nestor` MCP entry.
- If two skills share a name between Nestor and Nestor Beta and your app cannot hold both
  (such as `check-for-updates`), keep the one from Nestor and tell the user.
- If something else uses the name `nestor-beta`, if an existing third-party skill already
  uses the name of a Nestor Beta skill in a shared space, or if a step would replace or
  remove an existing entry, stop and ask the user (ignoring cloud-synced entries when your
  app allows them to coexist with a local user-account installation, as in `setup.md`).

## Finish

Check that your app lists the expected skills of both plugins for the user's account
(accounting for any skill kept from Nestor on a flat-space collision such as
`check-for-updates`) and, when you installed through your app's plugin system, that it
lists the `nestor-beta` plugin as installed and enabled. Its other components are optional
and load only in the apps built for them: do not look for them, and do not report their
absence as a failure. Say clearly what could not be verified until a reload or a new
conversation, then finish as `setup.md` says.

Tell the user which plugins you added, which were already there, and how to remove each one
(noting that `nestor-beta` must be removed before `nestor`).
