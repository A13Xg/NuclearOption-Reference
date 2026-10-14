# Mission corpus

Small edits of two Mission Editor saves (`examples/heartland-units.json`, `examples/objective-chain.json`) that pin what the validator says about the awkward cases: a misspelt field, a duplicate name, a missing field, an older `JsonVersion`, Unicode names, a UTF-16 or BOM-prefixed file, a dangling reference, a NaN. `make_corpus.py` writes the files and says what was edited in each; `expected.json` holds the verdict for each; `tests/test_corpus.py` checks both, and also that every editor-written mission in the repository (`examples/`, `test_cases/session5/editor_saved/`) and every compiled pattern survives a load and save through `nomlib.ops` unchanged, with the same verdict before and after.

The fixtures are derived from the repository's own saves, not copied from Steam Workshop items. Workshop missions on the owner's machine (JsonVersion 2 to 6) were used once to find which fields real saves carry (`schema/coverage.json`, TODO O16), not stored.
