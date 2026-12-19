# Prove level

Show that a test fails when the rule breaks. This level writes, but only in a throwaway
copy, and only after the user's distinct "yes".

1. Create a disposable copy: a temporary detached worktree,
   `git worktree add --detach <temp-dir> HEAD`, with `<temp-dir>` outside the user's
   working tree. Never edit the user's checkout.
2. In the copy, run only the targeted tests cited by the test level and check that they
   pass before any change. If they fail, stop and report it.
3. Break the rule on purpose with the smallest change at the guard the code level cited.
4. Run the same targeted tests only, never the full suite.
5. Check that a test fails, and for the expected reason: the assertion linked to the
   Then, not a compile error or an unrelated failure.
6. Clean up: `git worktree remove --force <temp-dir>`, then check with
   `git worktree list` and a directory listing that the copy is gone. Report any leftover.

Say that the proof holds for this mutation, not for the whole rule: another way to break
the rule might go unnoticed.

Report the mutation, the failing assertion with file and line, the cleanup check, and
the evidence log.
