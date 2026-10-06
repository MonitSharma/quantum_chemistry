from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.half_space_decoder import SpinSampleStream, decode_half_space


def test_exact_B_order_hash_and_support_shortfall():
    core = [get_hf_determinant(1, 1)]
    a = SpinSampleStream("alpha", (1, 2, 1, 4), 7, "fixture")
    b = SpinSampleStream("beta", (1, 2, 1, 4), 7, "fixture")
    decoded = decode_half_space(a, b, core, norb=3, nelec=(1, 1), B=3,
                                pair_candidate_cap=20)
    assert decoded.status == "ok" and decoded.returned_B == 3
    again = decode_half_space(a, b, core, norb=3, nelec=(1, 1), B=3,
                              pair_candidate_cap=20)
    assert decoded.additions == again.additions
    assert decoded.additions_hash == again.additions_hash
    assert decoded.decoder_hash == again.decoder_hash
    short = decode_half_space(a, b, core, norb=3, nelec=(1, 1), B=9,
                              pair_candidate_cap=20)
    assert short.status == "support_shortfall" and short.returned_B == 8
    assert len(set(short.additions)) == 8
    assert not set(short.additions) & set(core)


def test_candidate_cap_is_enforced():
    a = SpinSampleStream("alpha", (1, 2, 4), None, "fixture")
    b = SpinSampleStream("beta", (1, 2, 4), None, "fixture")
    result = decode_half_space(a, b, [], norb=3, nelec=(1, 1), B=5,
                               pair_candidate_cap=2)
    assert result.pairs_considered == 2
    assert result.status == "support_shortfall"
