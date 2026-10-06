import hashlib

from scripts.reporting.validate_docs import origin_hash_matches


def test_historical_text_digest_survives_checkout_but_rejects_content_changes(tmp_path):
    original = b'{"energy": -1.0}\r\n'
    digest = hashlib.sha256(original).hexdigest()
    path = tmp_path / 'result.json'
    path.write_bytes(original.replace(b'\r\n', b'\n'))
    assert origin_hash_matches(path, digest)
    path.write_bytes(b'{"energy": -2.0}\n')
    assert not origin_hash_matches(path, digest)


def test_binary_digest_remains_byte_exact(tmp_path):
    path = tmp_path / 'checkpoint.bin'
    original = b'\x00\r\n\x01'
    digest = hashlib.sha256(original).hexdigest()
    path.write_bytes(original)
    assert origin_hash_matches(path, digest)
    path.write_bytes(original.replace(b'\r\n', b'\n'))
    assert not origin_hash_matches(path, digest)
