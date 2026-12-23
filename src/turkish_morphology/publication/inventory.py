"""Generate an unassigned, unscored pool with disjoint suffix panels."""
import argparse
from collections import Counter, defaultdict
import hashlib
from importlib.metadata import version
import json
import logging
from pathlib import Path
import re

from ..data.handoff import check_matched_bundles
from ..data.nominal import CASES, VOWELS, paradigm
from ..data.pilot import candidate, stratum
from ..data.screening import build_index
from ..data.validation import load_jsonl, turkish_lower, validate_records
from ..experiments import sha256

CONFIG = Path("configs/publication.json")
RAW = Path("data/raw")
POOL = Path("data/processed/matched-case-02")
SOURCE = Path("data/source_registry.json")
PRIOR = Path("data/splits/expanded-d014")
PACKET = Path("data/processed/independent-v1")
# Conservative pre-screen. Expert review still required for every retained noun.
EXCLUDE = set("""akciğer anneanne alışveriş ayakkabı başbakan binbaşı büyükbaba cumartesi
darboğaz dayızade delikanlı işbaşı karabiber karafatma kasımpatı kırmızı merhaba neci
pazartesi sözleşme yüzbaşı padişah elit eski evet iyi güzel yakın kolay var kâr kar
haş bun şule elif ahçı yarı bey saye sol doğru dolu falan haf say san son zor
dış geri merhaba üst ayda çünkü mayıs cuma salı çarşamba ikna tamam adamlar
makina folklor rol gol söz alım doğal kullanım yapım imza üzerinden""".split())


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def panel():
    # Rotate possession across cases. Each arm sees both numbers and each
    # possessive marker four times. A and B have the same suffix-count profile.
    groups = {}
    persons = ("1SG", "1PL", "2PL")
    for j, case in enumerate(CASES):
        for shift, arm in enumerate(("A", "B")):
            for k, num in enumerate(("Sing", "Plur")):
                groups[num, persons[(j+k+shift) % 3], case] = arm
        neutral = persons[(j+2) % 3] if case in ("Gen", "Acc") else None
        groups["Sing", neutral, case] = "N"
    if Counter(groups.values()) != {"A": 12, "B": 12, "N": 6}:
        raise ValueError("Panel collision")
    return groups


def tokens(path):
    sentence = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("# sent_id = "):
            sentence = line[12:]
        f = line.split("\t")
        if len(f) == 10 and f[0].isdigit():
            yield sentence, int(f[0]), f[1], f[2], f[3]


def references(cfg):
    registry = {s["source_id"]: s for s in read(SOURCE)["sources"]}
    gb, dictionary = RAW/"tr_gb-ud-test.conllu", RAW/"master-dictionary.dict"
    boun = RAW/cfg["boun"]["file"]
    if sha256(boun) != cfg["boun"]["sha256"]:
        raise ValueError("BOUN input mismatch")
    hits = {"gb": build_index(registry["ud-tr-gb"], gb),
            "dictionary": build_index(registry["zemberek-master"], dictionary),
            "boun": Counter()}
    freq = Counter()
    for _, _, form, lemma, pos in tokens(boun):
        hits["boun"].update({turkish_lower(form), turkish_lower(lemma)})
        if pos == "NOUN":
            freq[turkish_lower(lemma)] += 1
    nouns = {}
    for sid, token, _, lemma, pos in tokens(gb):
        if pos == "NOUN":
            nouns.setdefault(lemma, (sid, token))
    regular = set()
    flagged = set()
    for line in dictionary.read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.startswith("##"):
            if len(line.split()) == 1:
                regular.add(line.strip())
            if any(k in line for k in ("LastVowelDrop", "InverseHarmony", "Doubling",
                                       "CompoundP3sg", "A:Voicing")):
                flagged.add(line.split()[0])
    return hits, freq, nouns, regular - flagged


def prior():
    split = read(PRIOR/"split.json")
    packet = read(PACKET/"manifest.json")
    reserved = set(split["exclude_from_main_test"])
    surfaces = set()
    for p, digest_ in [(PRIOR/"dataset.jsonl", split["dataset_sha256"]),
                       (PACKET/"candidates.jsonl", packet["file_sha256"]["candidates.jsonl"]),
                       (PACKET/"attempts.jsonl", packet["file_sha256"]["attempts.jsonl"])]:
        if sha256(p) != digest_:
            raise ValueError("Changed prior evidence")
        for row in load_jsonl(p):
            if "nonce" in row:
                reserved.add(row["nonce"])
            else:
                reserved.add(row["root"])
                surfaces.add(row["surface"])
    return reserved, surfaces


def conflicts(x, used):
    return any(x.startswith(y) or y.startswith(x) for y in used)


def matches(analyzer, root, form):
    number, owner, case = (form["features"][k] for k in ("Number","Person[psor]","Case"))
    target = ["Noun", "A3sg" if number == "Sing" else "A3pl"]
    if owner:
        target.append("P" + owner + ("sg" if form["features"]["Number[psor]"]=="Sing" else "pl"))
    if case != "Nom":
        target.append(case)
    readings = analyzer._parse(form["surface"])
    return any(x.dict_item.lemma == root and [m.id_ for m,_ in x.morphemes] == target
               for x in readings), len(readings)


def forms(root, groups):
    full = paradigm(root)
    counts = Counter(f["surface"] for f in full.values())
    if any(counts[full[k]["surface"]] != 1 for k in groups):
        raise ValueError(f"Ambiguous panel for {root}")
    return {k: full[k] for k in groups}, set(counts)


def band(count):
    return "0" if count == 0 else "1-4" if count < 5 else "5+"


def make(output):
    from zeyrek import MorphAnalyzer
    if version("zeyrek") != "0.1.3":
        raise ValueError("Zeyrek 0.1.3 required for the checked single-word API")
    logging.getLogger("zeyrek").setLevel(logging.ERROR)
    analyzer = MorphAnalyzer()
    cfg = read(CONFIG)
    hits, freq, nouns, regular = references(cfg)
    clusters = re.compile("[^aeıioöuü]{2,}")
    seen_clusters = {c for word in hits["dictionary"] for c in clusters.findall(word)}
    reserved, prior_forms = prior()
    used, occupied = set(reserved), set(prior_forms)
    groups = panel()
    seed = cfg["seed"]
    eligible = [x for x in nouns if x in regular and x not in EXCLUDE and
                re.fullmatch("[abcçdefgğhıijklmnoöprsştuüvyz]{3,9}", x)
                and any(v in x for v in VOWELS) and x[-1] not in "pçkt"
                and not conflicts(x, reserved)]
    buckets = defaultdict(list)
    for root in sorted(eligible, key=lambda x: digest(f"{seed}:{x}")):
        buckets[stratum(root), band(freq[root])].append(root)
    # Interleave strata instead of taking the first nouns in corpus order.
    order = sorted((i, digest(f"{seed}:{key}"), x)
                   for key, pool in buckets.items() for i, x in enumerate(pool))
    records, inventory, attempts, evidence, rejected = [], [], [], [], []
    for _, _, root in order:
        if len(inventory) == cfg["pool"]:
            break
        real, real_set = forms(root, groups)
        if conflicts(root, used) or real_set & occupied:
            rejected.append(dict(root=root, reason="family or form collision"))
            continue
        readings = {k: matches(analyzer, root, v) for k,v in real.items()}
        if not all(match for match,_ in readings.values()):
            rejected.append(dict(root=root, reason="real analysis missing"))
            continue
        for n in range(1, 101):
            word = candidate(root, seed, n)
            if (any(c not in seen_clusters for c in clusters.findall(word)) or
                    (root[:2] != word[:2] and clusters.match(root))):
                attempts.append(dict(root=root, nonce=word, attempt=n, reason="cluster"))
                continue
            nonce, nonce_set = forms(word, groups)
            flags = {k: sum(index[x] for x in nonce_set) for k, index in hits.items()}
            reason = ("unchanged" if root == word else "family or surface"
                      if conflicts(word, used) or nonce_set & (occupied | real_set)
                      else "exact hit" if any(flags.values()) else None)
            if not reason and any(analyzer._parse(v["surface"]) for v in nonce.values()):
                reason = "nonce has a morphological reading"
            attempts.append(dict(root=root, nonce=word, attempt=n, hits=flags, reason=reason))
            if not reason:
                break
        else:
            rejected.append(dict(root=root, reason="no match"))
            continue
        pair = f"case-{len(inventory)+1:03}"
        used.update([root, word])
        occupied.update(real_set | nonce_set)
        inventory.append(dict(pair_id=pair, lemma=root, nonce=word, sentence=nouns[root][0],
                              token=nouns[root][1], stratum=stratum(root), count=freq[root],
                              frequency_band=band(freq[root]), attempt=n,
                              multiple_real_readings=sum(k>1 for _,k in readings.values())))
        for key, arm in groups.items():
            for kind, item in (("real", real[key]), ("nonce", nonce[key])):
                example = "case-" + digest(f"{cfg['version']}:{pair}:{item['surface']}")[:20]
                records.append(dict(**item, id=example, pair_id=pair, root_id=f"{pair}-{kind}",
                                    root=item["segments"][0], root_type=kind, schema_version="0.1.0",
                                    split="unassigned", validation_status="pending", reviewers=[],
                                    screening_status="pending" if kind=="nonce" else "not_applicable",
                                    source_id="pilot-nonce-v1" if kind=="nonce" else "ud-tr-gb",
                                    notes=f"Prospective candidate, panel {arm}. No individual vote."))
                if kind == "nonce":
                    evidence.append(dict(id=example, pair_id=pair, real_readings=readings[key][1],
                                         nonce_readings=0, panel=arm,
                                         hits={s: index[item["surface"]] for s,index in hits.items()}))
    if len(inventory) != cfg["pool"]:
        raise ValueError(f"Only {len(inventory)} eligible pairs among {len(eligible)}")
    check_matched_bundles(records)
    result = validate_records(records, sources=read(SOURCE))
    if not result.valid:
        raise ValueError(result.errors[:6])
    output.mkdir(parents=True, exist_ok=False)
    files = {}
    for name, rows in (("candidates", records), ("inventory", inventory), ("attempts", attempts),
                       ("screening", evidence), ("rejected", rejected)):
        p = output/(name+".jsonl")
        with p.open("x", encoding="utf8", newline="\n") as stream:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False, sort_keys=True), file=stream)
        files[p.name] = sha256(p)
    audit = dict(scope="candidate-only", release=False, version=cfg["version"], pairs=len(inventory),
                 rows=len(records), distinct_surfaces=len({r["surface"] for r in records}),
                 config_sha256=sha256(CONFIG), registry_sha256=sha256(SOURCE),
                 d014_split=sha256(PRIOR/"split.json"), earlier_packet=sha256(PACKET/"manifest.json"),
                 source_nouns=len(nouns), eligible_before_pairing=len(eligible),
                 prior_roots_reserved=len(reserved), frequency=Counter(r["frequency_band"] for r in inventory),
                 strata=Counter(r["stratum"] for r in inventory), panel=Counter(groups.values()),
                 nonce_form_lookups=3*len(evidence), attempts=len(attempts), zeyrek=version("zeyrek"),
                 files=files, code=sha256(Path(__file__)))
    (output/"manifest.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2),encoding="utf8")
    return audit


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=POOL)
    print(json.dumps(make(cli.parse_args().output), ensure_ascii=False))
