## Summary

What changed and why, in one paragraph.

## Version

`a.b.c.d -> a.b.c.e`, or: no version change.

## Checklist

Each line comes from a defect in docs/METHODOLOGY.md or a rule of ENGINEERING.md.

- [ ] `make verify` green on the owner's Mac, where the denylist is (F7).
- [ ] `sfgeo.py` unchanged, or a new `VERSION` released as docs/RELEASING.md says (D9).
- [ ] A new sentence in README about what sfgeo does has its check in `tests/lint_claims.py` (F10, F11, F12).
- [ ] A new guarantee has a mutant in `tools/mutation.py`, killed by every check named for it (F14).
- [ ] A new output field is in the privacy test's known fields and in README's field table (F12).
- [ ] A changed fact searched for and changed wherever it is used in passing (ENGINEERING.md, section 8).
- [ ] The changelog entry names the defect, under a heading in the documented form.
- [ ] The diff read once in Files changed, as a stranger would read it.

## Out of scope

What this deliberately leaves alone, so that review does not chase it.
