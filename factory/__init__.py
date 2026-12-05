"""DinoTitans Coding Task Factory.

Turns a curated catalog of feature specs into Harbor-format coding tasks for
a pinned commit of a Python repository (pallets/click 8.5.1 by default).

Pipeline stages (each one is its own module):

1. ``repo``      clone and pin the target repo, check commit and tag.
2. ``scanner``   AST inventory of the package (modules, classes, methods, kwargs).
3. ``catalog``   load feature specs (instruction, reference patch, hidden tests).
4. ``proposer``  check novelty and anchors against the inventory, and pick a
                 diverse set of specs (optional external LLM hook).
5. ``validator`` apply each patch in a throwaway git worktree, run the
                 tests with and without it, and derive FAIL_TO_PASS /
                 PASS_TO_PASS.
6. ``packager``  write the Harbor task directory.
"""

__version__ = "1.0.0"
