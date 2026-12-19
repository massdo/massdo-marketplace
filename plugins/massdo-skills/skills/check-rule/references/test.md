# Test level

Find whether a test requires the rule, or its opposite.

1. Read the repository's test strategy first: README, contributing guide, test scripts,
   CI workflow. Note every test layer: unit, integration, HTTP, end-to-end, acceptance,
   Cucumber or other Gherkin features.
2. Search every layer, starting from the code the code level cited and from the rule's
   synonyms. Never conclude absent from unit tests alone.
3. Link an assertion to the Then. Cite the assertion with file and line, not the test
   name: a name can promise what the test does not check.
4. Rule out the neighbouring case: a test of a similar but different behaviour (one
   client instead of several, a create instead of an update) does not confirm the rule.
5. Tell a fake or in-memory store from the real database. A test on a fake confirms the
   logic, not the storage; say which one the assertion runs against.
6. A test that asserts the opposite of the rule makes the verdict contradicted; say
   whether it records a decision or an oversight.

Do not run tests at this level unless the user asked; reading is enough.

Report the verdict, each cited assertion, and the evidence log.
