"""Decide whether a push changed files used by the production Docker build."""

import subprocess
import sys
from pathlib import Path


def image_changed(before: str, after: str, root: Path = Path(".")) -> bool:
    """Compare two Git trees using the repository's allowlist of Docker inputs."""
    paths = ["Dockerfile", ".dockerignore"]
    lines = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
    rules = [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]
    # Only translate this project's deny-all followed by root-relative src/ globs.
    if not rules or rules[0] != "**" or any(not rule.startswith("!src/") for rule in rules[1:]):
        raise ValueError("Review the deployment filter for the new .dockerignore format")
    paths.extend(f":(glob){rule[1:]}" for rule in rules[1:])

    # TypeScript checks these files, but Vite does not ship them in the client.
    paths.extend([
        ":(exclude)src/frontend/playwright.config.ts",
        ":(exclude,glob)src/frontend/src/**/*.test.*",
        ":(exclude,glob)src/frontend/src/**/*.spec.*",
        ":(exclude,glob)src/frontend/src/**/*.md",
    ])
    # Treat a move out of the build context as a deletion. A Git error must fail CI.
    diff = ["git", "diff", "--name-only", "--no-renames", "-z", before, after, "--", *paths]
    return bool(subprocess.check_output(diff, cwd=root))


if __name__ == "__main__":
    changed = image_changed(sys.argv[1], sys.argv[2])
    print(f"changed={str(changed).lower()}")
