from scripts.qat_phase_b5.dice_bitstrings import bits_to_int


def test_dice_csv_round_trip_uses_standard_binary_text_order():
    text = "00010111111111110111"
    mask = bits_to_int(text)
    assert mask == int(text, 2)
    assert (mask & ((1 << 15) - 1)).bit_count() == 14
    assert mask & (1 << 16)
