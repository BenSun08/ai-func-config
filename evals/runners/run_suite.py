"""Run the chosen test policy once. Later invocations check the preserved evidence."""

import argparse

from evals.runners.comparison import equal, require
from evals.runners.references import digest, read_json
from evals.runners.study import REPORTS, _artifact, archive_pin, decision, execute, git_head, verify


def run():
    path = REPORTS / "decision.json"
    require(path.is_file() and not path.is_symlink(), "Missing validation decision")
    raw = _artifact(path)
    choice = read_json(raw)
    equal(digest(raw), archive_pin("decision"), "Wrong decision seal")
    equal(choice, decision(), "Decision differs from validation record")
    output = REPORTS / "test"
    if output.exists() or "test" in read_json(_artifact(REPORTS / "receipts.json")):
        require(
            choice.get("split") == "test" and choice.get("policy") == "function",
            "Inconsistent test decision",
        )
        report = verify(output, "test", expected_digest=archive_pin("test"))
        equal(report["policy"], choice["policy"], "Changed test policy")
        print("Reused original test observations. Verified without another application run.")
    else:
        if not execute("test", output, git_head(), policy=choice["policy"]):
            raise SystemExit(f"Test gate failed. Preserve {output} and report every failure.")
        print("First and only execution of the v0.1 candidate on frozen families.")
    print(output / "summary.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["test"], required=True)
    parser.parse_args()
    run()
