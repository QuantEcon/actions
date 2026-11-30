# template-permissions

Fixtures for the gate's step "Check each template that calls a reusable workflow grants what
its jobs ask for" (#366). Each directory under `cases/` is a `templates/` of its own, checked
against the called workflows in `workflows/`; `cases.txt` gives each case's answer, `pass`, or
`fail` and a phrase its error must hold. The gate runs every case before it checks the
repository's own templates, so a check that passes what it should refuse, or fails on a value
it should read, fails the gate.
