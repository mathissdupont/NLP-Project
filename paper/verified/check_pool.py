"""Replay the D015 prefilter from public sources, without review logs or scores."""

from pathlib import Path
import re

from turkish_morphology.data.pilot import generate, read_roots
from turkish_morphology.experiments import sha256
from turkish_morphology.publication.inventory import (
    CONFIG, EXCLUDE, RAW, SOURCE, VOWELS, conflicts, forms, panel, read, references,
)


def reserved_roots(indexes):
    # Pilot and extension reserve rejected nonce proposals as well as retained stems.
    reserved = set()
    for name, offset in (("pilot_roots", 0), ("pilot_extension", 12), ("independent", 100)):
        cfg = read(Path("configs") / f"{name}.json")
        roots = read_roots(RAW / "tr_gb-ud-test.conllu", cfg["tokens"])
        _, attempts, _, _ = generate(cfg, roots, indexes, pair_offset=offset, reserved=reserved)
        reserved.update(roots)
        reserved.update(attempt["nonce"] for attempt in attempts)
    return reserved


def verify():
    manifest = read(Path("reports/D015/inventory-summary.json"))["manifest"]
    if sha256(CONFIG) != manifest["config_sha256"] or sha256(SOURCE) != manifest["registry_sha256"]:
        raise ValueError("D015 configuration or source registry changed")
    hits, _, nouns, regular = references(read(CONFIG))
    reserved = reserved_roots({"ud-tr-gb": hits["gb"], "zemberek-master": hits["dictionary"]})
    # Recount the pre-pairing stage only. Surface collisions are checked later.
    eligible = set(nouns).intersection(regular).difference(EXCLUDE)
    stems = [s for s in eligible if re.fullmatch("[abcçdefgğhıijklmnoöprsştuüvyz]{3,9}", s)
             and s[-1] not in "pçkt" and VOWELS & set(s) and not conflicts(s, reserved)]
    counts = dict(source_nouns=len(nouns), prior_roots_reserved=len(reserved),
                  eligible_before_pairing=len(stems))
    if any(manifest[k] != n for k, n in counts.items()):
        raise ValueError(f"Unexpected prefilter counts: {counts}")
    groups = panel()
    for stem in stems:
        forms(stem, groups)  # Reject collisions against the full 84-bundle paradigm.
    print(counts)
    print(f"Checked {len(stems) * len(groups)} regular panel forms before pairing")


if __name__ == "__main__":
    verify()
