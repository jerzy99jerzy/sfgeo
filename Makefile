# `make verify` is the only gate, and CI calls it rather than restating it
# (ENGINEERING.md, section 2). Cheapest checks first, so a leak or a stray file
# fails in a second rather than after the suite.
#
# `make test` is the suite alone, with nothing but Python: what README tells a
# reader to run. Every other target needs the tools in requirements-dev.txt.

PY ?= python3

.PHONY: verify test coverage lint hygiene disclosure prose claims layout mermaid mutation clean help

verify: hygiene disclosure prose claims layout mermaid lint coverage mutation
	@echo "verify: OK"

help:
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/'

test:        ## the suite, standard library only; refuses a run with no tests
	$(PY) -W error tools/run_tests.py

# The privacy test starts sfgeo.py as a child process, the way systemd does;
# pyproject.toml has coverage follow it there, and `combine` adds the children.
coverage:    ## the suite under coverage, against the floor in pyproject.toml
	$(PY) -m coverage erase
	$(PY) -W error -m coverage run tools/run_tests.py
	$(PY) -m coverage combine -q
	$(PY) -m coverage report

lint:        ## ruff and mypy; both are required, a missing tool fails
	$(PY) -m ruff check .
	$(PY) -m mypy

hygiene:     ## transfer files, developer paths, changelog against version and tags
	$(PY) tests/lint_hygiene.py

disclosure:  ## the owner's denylist and generic identifiers, over files and commits
	$(PY) tests/lint_disclosure.py

prose:       ## em-dashes, provenance labels, contrast ceilings
	$(PY) tests/lint_prose.py

claims:      ## what README says, checked against the code, the unit and the data
	$(PY) tests/lint_claims.py

layout:      ## README's map of the repository, against the tree
	$(PY) tests/lint_layout.py

mermaid:     ## diagrams parse on GitHub, the D2 copy agrees, none is drawn in ASCII
	$(PY) tests/lint_mermaid.py

# Measured on 2026-11-28 at 33 to 34 seconds on Python 3.13; the cost is written
# here so that nobody has to discover it. It copies the tree and runs each
# mutant's checks.
mutation:    ## break each guarantee in a copy; its checks have to fail
	$(PY) tools/mutation.py

clean:
	rm -rf .coverage .coverage.* htmlcov .mypy_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
