"""Character alignment for isolated words; no ML imports."""


class AlignmentError(ValueError):
    """An example cannot supply a complete, known target word."""


def align_word(surface, encoding, *, unknown_id, max_length):
    """Return non-special token positions only after checking full coverage.

    Offsets refer to the original Python string, not to morphological segments.
    The caller must tokenize without truncation. Overlength inputs are rejected
    before the encoder sees them, rather than pooled after partial truncation.
    """
    if not surface or not surface.isalpha():
        raise AlignmentError("invalid_isolated_word")
    ids = encoding["input_ids"]
    offsets = encoding["offset_mapping"]
    special = encoding["special_tokens_mask"]
    attention = encoding["attention_mask"]
    if not (len(ids) == len(offsets) == len(special) == len(attention)):
        raise AlignmentError("inconsistent_token_metadata")
    if len(ids) > max_length:
        raise AlignmentError("would_truncate_target")
    positions, covered = [], set()
    previous_start = -1
    for i, (token, span, is_special, active) in enumerate(zip(ids, offsets, special, attention)):
        if is_special or not active:
            continue
        if token == unknown_id:
            raise AlignmentError("unknown_target_token")
        start, end = span
        if not 0 <= start < end <= len(surface) or start < previous_start:
            raise AlignmentError("invalid_target_offset")
        previous_start = start
        covered.update(range(start, end))
        positions.append(i)
    if not positions or covered != set(range(len(surface))):
        raise AlignmentError("incomplete_target_coverage")
    return positions
