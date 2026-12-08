
import pytest

from services.security import hash_password, verify_password


def test_hash_password_returns_string():
    """哈希结果应为字符串。"""
    result = hash_password("123456")
    assert isinstance(result, str)


def test_hash_password_format():
    """哈希结果应包含算法、迭代次数、盐和摘要。"""
    result = hash_password("123456")
    algorithm, iterations, salt, digest = result.split("$")

    assert algorithm == "pbkdf2_sha256"
    assert int(iterations) == 240_000
    assert len(salt) == 32
    assert len(digest) == 64


def test_hash_password_uses_random_salt():
    """相同密码重复哈希应产生不同结果。"""
    first = hash_password("123456")
    second = hash_password("123456")

    assert first != second


def test_hash_password_accepts_minimum_length():
    """长度恰好为6的密码应允许哈希。"""
    assert hash_password("123456")


def test_hash_password_rejects_short_password():
    """长度不足6的密码应抛出ValueError。"""
    with pytest.raises(ValueError):
        hash_password("12345")


def test_verify_password_with_correct_password():
    """正确密码应通过验证。"""
    encoded = hash_password("123456")

    assert verify_password("123456", encoded) is True


def test_verify_password_with_wrong_password():
    """错误密码不应通过验证。"""
    encoded = hash_password("123456")

    assert verify_password("654321", encoded) is False


def test_verify_password_with_wrong_algorithm():
    """不支持的哈希算法应返回False。"""
    assert verify_password(
        "123456",
        "unknown$240000$salt$abcdef"
    ) is False


def test_verify_password_with_invalid_format():
    """格式不完整的哈希字符串应返回False。"""
    assert verify_password("123456", "invalid-format") is False


def test_verify_password_with_invalid_iterations():
    """迭代次数不是整数时应返回False。"""
    assert verify_password(
        "123456",
        "pbkdf2_sha256$invalid$salt$abcdef"
    ) is False


def test_verify_password_with_none_encoded():
    """哈希字符串为空对象时应安全返回False。"""
    assert verify_password("123456", None) is False
