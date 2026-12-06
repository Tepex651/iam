import secrets

import pytest

from app.exceptions.token import TokenFormatInvalid


def test_generate_selector_length(codec):
    selector = codec.generate_selector()

    assert isinstance(selector, str)
    assert len(selector) == 22


def test_generate_validator_length(codec):
    validator = codec.generate_validator()

    assert isinstance(validator, str)
    assert len(validator) == 43


def test_round_trip_encode_and_split(codec):
    selector = codec.generate_selector()
    validator = codec.generate_validator()
    token = codec.encode(selector, validator)
    # check that the token has exactly one dot
    assert token.count(".") == 1

    split_selector, split_validator = codec.split(token)

    assert split_selector == selector
    assert split_validator == validator


def test_hash_validator_returns_binary_sha256(codec):
    expected = bytes.fromhex("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    assert codec.hash_validator("abc") == expected


@pytest.mark.parametrize("matches", [True, False])
def test_verify_validator(codec, matches):
    validator = codec.generate_validator()
    stored_validator = validator if matches else codec.generate_validator()
    assert codec.verify_validator(validator, codec.hash_validator(stored_validator)) is matches


def test_verify_missing_hash_compares_against_dummy_but_rejects(codec, mocker):
    validator = codec.generate_validator()
    compare = mocker.patch.object(secrets, "compare_digest", return_value=True)

    assert codec.verify_validator(validator, None) is False
    compare.assert_called_once_with(codec.hash_validator(validator), bytes(32))


@pytest.mark.parametrize(
    "raw_token",
    [
        "",
        "no-dot",
        "too.many.dots",
        ".",
        ".validator",
        "selector.",
        f"{'a' * 21}.{'b' * 44}",
        f"{'a' * 22}.{'b' * 4096}",
        f"{'a' * 21}+.{'b' * 43}",
        f"{'a' * 22}.{'b' * 42}é",
    ],
)
def test_split_invalid_format_raises_exception(codec, raw_token):
    with pytest.raises(TokenFormatInvalid):
        codec.split(raw_token)
