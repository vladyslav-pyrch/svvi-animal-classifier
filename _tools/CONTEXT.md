# Workspace tools · validate the ICM structure

## Inputs
- Working `../AGENTS.md`, `../CONTEXT.md` and the changed routes, checks or templates.
- Reference `links.py`, `work.py`, `test_workspace.py` and `../.github/workflows/ci.yml`.

## Process
1. Keep scripts standard-library only. Preserve the [ICM license](ICM-LICENSE) for the adapted link checker and starter contracts. Respect user files, relative paths and names with spaces and diacritics.
2. Run `python -I _tools/links.py` from the repository root. It prunes generated directories before walking. For a temporary machine-readable graph add `--graph graph.jsonl`. Regenerate indexes from files rather than maintaining a second routing list.
3. Run `python -I _tools/test_workspace.py`. For changes to the workflow, also use [the CLI](../workflow/CONTEXT.md) with a fresh slug. Test successful and blocked paths. Never use a real model run to test the tool.
4. Walk from the root to the changed task, check its inputs, follow the impact row to one consumer and match its verification rule. Update [CI](../.github/workflows/ci.yml) and [commands](../_shared/verification.md) together.

## Outputs
Maintained scripts and contracts. Keep test fixtures temporary. Store actual results in the current change record.

## Check
Both commands pass and the task can be located with the entry plus at most two further reads. Write the verdict beside the change output.
