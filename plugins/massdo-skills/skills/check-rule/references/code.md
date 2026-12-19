# Code level

Find whether the code enforces the Then of the rule.

1. Start from the stored state the rule is about: column, field, file or key.
2. Follow the read and write paths to that storage, through adapters and repositories.
3. List ALL writers of that state, not the first one found. One unguarded writer makes
   the verdict partial or contradicted.
4. Look for the inverse operation (for example an explicit undo) and for contrary
   evidence: a reset, a migration, a cache or a client that rewrites the state.
5. Search by synonyms too: the user's words differ from the code's (read, seen,
   acknowledged, viewed; delete, remove, archive, trash).

Separate server-side enforcement from client-side behaviour; say which side holds it.
An intended exception, such as an explicit inverse operation, does not contradict the rule
if the rewritten rule allows it.

Cite each writer and guard with file and line. Report the verdict and the evidence log.
