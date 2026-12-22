# Turkish morphology · Expanded pilot

[English paper](paper.pdf) · [Turkish presentation with speaker notes](sunum.pptx) · [Slides in PDF](sunum.pdf) · [Layer profiles](layers.pdf)

Run `20261221T150517354489Z-24a78dd6` evaluated 36 pairs with five held out for testing. Two test pairs were previously examined in the pilot. See [methods, limitations and reproduction](../../docs/D014.md).

| Table | Scope |
| --- | --- |
| [Paired comparison](paired.csv) | Selected layers, mean test macro-F1, real minus nonce, conditional percentile limits, valid and omitted draws, seed SD |
| [Profiles](profiles.csv) | Every seed and layer, including both baseline classifiers |
| [Fragmentation](fragmentation.csv) | Subword counts per test group |
| [Composition](composition.csv) | Separate combination holdout with 20 test forms per side or 18 for possessor labels |
| [Controls](controls.csv) | Lengths, random weights, first, mean and last pooling |
| [Repeated types](overlap.csv) | Training-type resubstitution and label shuffle |
| [Grouped errors](slices-42.csv) | Error counts by suffix count, subword count and harmony group, seed 42 |

Source material and review records stay local. The paper identifies the treebank, changes and license. These results describe an exploratory course experiment.
