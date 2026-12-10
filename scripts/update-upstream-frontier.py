#!/usr/bin/env python3
"""Refresh the README frontier from the enrolled baselines and credited records."""

import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
BEGIN = "<!-- BEGIN UPSTREAM FRONTIER -->"
END = "<!-- END UPSTREAM FRONTIER -->"
REPOSITORY = "MuncleUscles/pq-ratchets"
GITHUB = "https://github.com"
UPSTREAM_PRS = {
    "ethfalcon-core-evm": (212, "ZKNoxHQ/ETHFALCON", 63),
    "keccak-f1600-24r-evm": (241, "ZKNoxHQ/ETHDILITHIUM", 44),
}
# Keep the fused core immediately after the standalone normalization kernel.
ROW_ORDER = {"ethfalcon-core-evm": "ethfalcon-normalize512-evm"}
SPDX = re.compile(r"^\s*(?://|#|/\*|\*)\s*SPDX-License-Identifier:[ \t]*(.+)$", re.M)


def git(*args):
    result = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, check=False
    )
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", errors="replace").strip())
    return result.stdout


def tree(commit, directory):
    entries = git("ls-tree", "-rz", commit, "--", directory).decode().split("\0")
    blobs = set()
    for entry in filter(None, entries):
        metadata, path = entry.split("\t", 1)
        if metadata.startswith("100") and metadata.split()[1] == "blob":
            blobs.add(path)
    return blobs


def show(commit, path):
    return git("show", f"{commit}:{path}")


def load_targets(research, research_baselines):
    # Main owns enrollment and carries definitions absent from the research tree.
    policy = json.loads(show("HEAD", ".open-math/open-policy.json"))
    targets = {}
    for enrollment in policy["ratchets"]:
        name = enrollment["id"]
        if (
            name == "keccak24" or enrollment.get("active") is False
            or enrollment.get("status") in {"closed", "inactive"}
        ):
            continue
        directory = f"baselines/{name}"
        path = f"{directory}/target.json"
        ref = research if path in research_baselines else "HEAD"
        target = json.loads(show(ref, path))
        if target.get("active") is False or target.get("status") in {"closed", "inactive"}:
            continue
        for field in ("id", "baseline_value", "metric", "direction", "checker"):
            if target[field] != enrollment[field]:
                raise ValueError(f"{path} disagrees with enrollment on {field}")
        reference = f"{directory}/{target['reference']['file']}"
        target["baseline_size"] = bytecode_size(show(ref, reference).decode().strip())
        target["reference_hash"] = enrollment["reference_hash"]
        targets[name] = target
    return targets, next(item for item in policy["ratchets"] if item["id"] == "keccak24")


def bytecode_size(bytecode):
    return len(bytes.fromhex(bytecode.removeprefix("0x")))


def winning_reports(evidence, targets):
    winners = {}
    paths = sorted(tree(evidence, "reports"))
    if not paths:
        raise ValueError("the evidence ref has no reports")
    for path in paths:
        if not path.endswith(".json"):
            continue
        report = json.loads(show(evidence, path))
        if (report.get("status"), report.get("evidenceKind")) != ("credited", "ratchet"):
            continue
        if report["repository"] != REPOSITORY or report["record"]["status"] != "credited":
            continue
        attested = json.loads(report["evidenceJSON"])
        if attested["verification"] != "verified":
            continue
        ratchet = attested["ratchet"]
        name = ratchet["id"]
        target = targets.get(name)
        if not target or any(
            ratchet[field] != target[field] for field in ("metric", "checker", "reference_hash")
        ):
            continue
        value = ratchet["metric_value"]
        direction = 1 if target["direction"] == "minimize" else -1
        rank = (direction * value, report["pr"], path)
        if name not in winners or rank < winners[name][0]:
            winners[name] = rank, report, attested
    return winners


def link(label, url):
    return f"[{label}]({url})"


def pr_link(repo, number, label=None):
    return link(label or f"#{number}", f"{GITHUB}/{repo}/pull/{number}")


def blob_link(label, branch, path, repo=REPOSITORY):
    return link(label, f"{GITHUB}/{repo}/blob/{branch}/{quote(path)}")


def upstream_cell(target):
    upstream = target["upstream"]
    repo, commit = upstream["repository"], upstream["commit"]
    upstream_file = blob_link(f"{repo}@{commit[:8]}", commit, upstream["path"], repo)
    function = upstream["function"].split(" (", 1)[0]
    cell = f"{upstream_file} `{function}`"
    if target["checker"] == "evm-staged-keccak-v1":
        cell += " (800-byte `STATICCALL` helper)"
    return cell


def frontier_cells(target, winner, research, artifacts):
    if winner is None:
        return ["—"] * 4
    rank, report, attested = winner
    artifact_path = attested["artifact_path"]
    if artifact_path not in artifacts:
        raise ValueError(f"{artifact_path} is missing from the research ref")
    raw = show(research, artifact_path)
    if hashlib.sha256(raw).hexdigest() != attested["artifact_hash"]:
        raise ValueError(f"{artifact_path} differs from the credited artifact")
    artifact = json.loads(raw)
    size = f"{bytecode_size(artifact['bytecode']):,}"
    if cap := target.get("max_codesize"):
        size += f" / {cap:,}"

    source = artifact.get("source") or ""
    license_match = SPDX.search(source)
    license_cell = "— (pre-cutoff)"
    if license_match:
        license_cell = f"`{license_match[1].removesuffix('*/').strip()}`"

    staged = target["checker"] == "evm-staged-keccak-v1"
    compiler = artifact.get("compiler")
    source_label = "artifact"
    if source and (compiler or license_match):
        language = (compiler or {}).get("language")
        source_label = "generator" if language == "Python3" else "source"
    links = [
        pr_link(REPOSITORY, report["pr"]),
        blob_link(source_label, "research", artifact_path),
        blob_link("Z3 + CaDiCaL proof" if staged else "Z3 proof", "evidence", rank[2]),
    ]
    upstream_pr = UPSTREAM_PRS.get(target["id"])
    if upstream_pr and upstream_pr[0] == report["pr"]:
        _, repo, number = upstream_pr
        links.append(pr_link(repo, number, f"{repo}#{number}"))

    value = attested["ratchet"]["metric_value"]
    baseline = target["baseline_value"]
    change = f"{(value - baseline) / baseline:+.1%}".replace("-", "−")
    metric = "gas" if target["metric"] == "exec_gas" else target["metric"]
    return [f"**{value:,} {metric}** ({change})", f"{size} B", license_cell, " · ".join(links)]


def render_frontier(research, evidence):
    targets, closed = load_targets(research, tree(research, "baselines"))
    artifacts = tree(research, "research/artifacts")
    winners = winning_reports(evidence, targets)
    pinned, synthetic = [], []
    positions = {name: index for index, name in enumerate(targets)}

    def row_order(name):
        # Show the current upstream epoch first, then preserve enrollment order.
        enforces_spdx = targets[name].get("upstream", {}).get("enforce_spdx", False)
        return not enforces_spdx, positions.get(ROW_ORDER.get(name, name), positions[name])

    for name in sorted(targets, key=row_order):
        target = targets[name]
        metric = "gas" if target["metric"] == "exec_gas" else target["metric"]
        row = [f"`{name}`"]
        if target.get("upstream"):
            row.append(upstream_cell(target))
        row.append(f"{target['baseline_value']:,} {metric} ({target['baseline_size']:,} B)")
        row.extend(frontier_cells(target, winners.get(name), research, artifacts))
        (pinned if target.get("upstream") else synthetic).append("| " + " | ".join(row) + " |")

    snapshot = ""
    if winners:
        latest = max((report for _, report, _ in winners.values()), key=lambda report: report["completedAt"])
        snapshot = f" (snapshot as of PR #{latest['pr']}, {latest['completedAt'][:10]})"
    repo = f"{GITHUB}/{REPOSITORY}"
    return "\n".join([
        "## Upstream Frontier",
        "",
        f"Verified live `research` frontier across all {len(pinned)} upstream-pinned targets{snapshot}. "
        "Every row links directly to the pinned upstream file, the winning reproducible single-file "
        f"source or generator on [`research`]({repo}/tree/research), and its machine-checked Z3 "
        f"equivalence record on [`evidence`]({repo}/tree/evidence).",
        "",
        "| Target | Upstream (repo @ commit, function) | Baseline | Frontier (`research`) | Runtime size | License (SPDX) | Winning PR, Source & Proof |",
        "| --- | --- | ---: | ---: | ---: | --- | --- |",
        *pinned,
        "",
        "> **Reproduce bytecode locally:** Extract the single-file Solidity/Yul source or Python3 generator from the `research` branch with `pnp export-source research/artifacts/<slug>.json [OUT_FILE]` and rebuild with `solc 0.8.37+commit.f401782d --evm-version prague --metadata-hash none --no-cbor-metadata` (or `python3 -I -B` for `keccak-f1600-24r-evm`) to match `artifact.bytecode` byte for byte.",
        "> **Re-run the Z3 proof locally:** Run `pnp check research/submissions/<slug>.json` (or `scripts/verify_ratchet.py --local-dev` with `python3`, `z3-solver`, `anvil`, and `python-sat` for staged Keccak) to verify symbolic equivalence and worst-case Prague `exec_gas` against `baselines/<target>/Reference.sol`.",
        "",
        "<details>",
        f"<summary>Epoch 1 synthetic calibration kernels ({len(synthetic)} active, not upstream-pinned)</summary>",
        "",
        "| Target | Baseline | Frontier (`research`) | Runtime size | License (SPDX) | Winning PR, Source & Proof |",
        "| --- | ---: | ---: | ---: | --- | --- |",
        *synthetic,
        "",
        f"`keccak24` is closed (proved tight at {closed['baseline_value']:,} AND gates in "
        f"{pr_link(REPOSITORY, 8, 'PR #8')}).",
        "",
        "</details>",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="update README.md")
    mode.add_argument("--check", action="store_true", help="show a diff if README.md is stale")
    parser.add_argument("--research-ref", default="origin/research")
    parser.add_argument("--evidence-ref", default="origin/evidence")
    args = parser.parse_args()

    try:
        readme = ROOT / "README.md"
        original = readme.read_bytes().decode("utf-8")
        lines = original.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if line.rstrip("\r\n") == BEGIN]
        ends = [i for i, line in enumerate(lines) if line.rstrip("\r\n") == END]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            raise ValueError("README.md needs exactly one ordered pair of frontier markers")
        start, end = starts[0], ends[0]
        research, evidence = (
            git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()
            for ref in (args.research_ref, args.evidence_ref)
        )
        newline = lines[start][len(BEGIN):]
        block = render_frontier(research, evidence).replace("\n", newline) + newline
        current = "".join(lines[start + 1:end])
        if block == current:
            return 0
        if args.write:
            updated = "".join(lines[:start + 1]) + block + "".join(lines[end:])
            readme.write_bytes(updated.encode("utf-8"))
            return 0
        sys.stderr.writelines(difflib.unified_diff(
            current.splitlines(keepends=True), block.splitlines(keepends=True),
            fromfile="README.md (current frontier)", tofile="README.md (expected frontier)",
        ))
        return 1
    except (OSError, ValueError, KeyError) as error:
        print(f"Upstream Frontier: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
