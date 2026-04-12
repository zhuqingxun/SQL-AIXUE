"""密码哈希单元测试(对应 SEC-HASH-* 与 plan 任务 6 的 bcrypt 边界要求)。

本文件是 test_auth.py 中 TestPasswordHashing 的独立精简副本,便于按文件粒度运行:
    uv run python -m pytest tests/test_password.py -v

不依赖 MySQL,可在任何环境下执行。
"""

from __future__ import annotations

import time

import pytest


class TestHashPassword:
    """hash_password 行为与边界。"""

    def test_sec_hash_01_random_salt(self):
        from app.services.password import hash_password

        h1 = hash_password("password123")
        h2 = hash_password("password123")
        assert h1 != h2, "bcrypt 必须每次生成新盐,哈希结果不同"

    def test_sec_hash_02_bcrypt_prefix(self):
        from app.services.password import hash_password

        h = hash_password("anyPwd6")
        assert h.startswith("$2b$") or h.startswith("$2a$"), f"非 bcrypt 前缀: {h[:8]}"

    def test_sec_hash_03_not_contains_plaintext(self):
        from app.services.password import hash_password

        plain = "veryUniquePlaintext9876"
        h = hash_password(plain)
        assert plain not in h

    def test_cost_factor_reasonable(self):
        """cost factor 应 >= 10(安全底线)。bcrypt 哈希格式: $2b$<cost>$..."""
        from app.services.password import hash_password

        h = hash_password("abcdef")
        parts = h.split("$")
        cost = int(parts[2])
        assert cost >= 10, f"cost factor 过低: {cost}"

    def test_boundary_exactly_72_bytes(self):
        from app.services.password import hash_password, verify_password

        pwd = "a" * 72
        h = hash_password(pwd)
        assert verify_password(pwd, h) is True

    def test_over_72_bytes_raises(self):
        from app.services.password import hash_password

        with pytest.raises(ValueError):
            hash_password("a" * 73)

    def test_over_72_bytes_unicode(self):
        """中文 3 字节,25 个中文 = 75 字节 > 72,应抛。"""
        from app.services.password import hash_password

        with pytest.raises(ValueError):
            hash_password("汉" * 25)

    def test_72_bytes_unicode_boundary(self):
        """24 个中文 = 72 字节,恰好边界,应成功。"""
        from app.services.password import hash_password, verify_password

        pwd = "汉" * 24
        h = hash_password(pwd)
        assert verify_password(pwd, h) is True

    def test_ascii_empty_string(self):
        """空字符串应能生成哈希(bcrypt 允许)。"""
        from app.services.password import hash_password

        h = hash_password("")
        assert h.startswith("$2")


class TestVerifyPassword:
    """verify_password 的行为与鲁棒性。"""

    def test_sec_hash_05_correct_returns_true(self):
        from app.services.password import hash_password, verify_password

        h = hash_password("correctPwd")
        assert verify_password("correctPwd", h) is True

    def test_wrong_password_returns_false(self):
        from app.services.password import hash_password, verify_password

        h = hash_password("correct")
        assert verify_password("wrong", h) is False

    def test_empty_string_mismatches_nonempty(self):
        from app.services.password import hash_password, verify_password

        h = hash_password("nonempty")
        assert verify_password("", h) is False

    def test_non_bcrypt_hash_returns_false(self):
        """verify_password 对非 bcrypt 格式的 hashed 应优雅返回 False(plan 任务 6 GOTCHA)。"""
        from app.services.password import verify_password

        assert verify_password("anything", "plaintext-not-a-hash") is False
        assert verify_password("anything", "") is False
        assert verify_password("anything", "$1$notbcrypt") is False

    def test_unicode_password_roundtrip(self):
        from app.services.password import hash_password, verify_password

        pwd = "密码123中文"
        h = hash_password(pwd)
        assert verify_password(pwd, h) is True
        assert verify_password("密码123", h) is False

    def test_case_sensitive(self):
        from app.services.password import hash_password, verify_password

        h = hash_password("Password")
        assert verify_password("password", h) is False
        assert verify_password("Password", h) is True

    def test_sec_hash_04_constant_time_weak_assertion(self):
        """SEC-HASH-04(弱断言): 正确与错误密码的 verify 耗时不应出现数量级差异。

        仅做数据级粗测,不做严格 timing attack 断言。
        """
        from app.services.password import hash_password, verify_password

        h = hash_password("correctPassword")
        t1 = time.perf_counter()
        for _ in range(3):
            verify_password("correctPassword", h)
        elapsed_correct = time.perf_counter() - t1

        t2 = time.perf_counter()
        for _ in range(3):
            verify_password("wrongPassword!!", h)
        elapsed_wrong = time.perf_counter() - t2

        ratio = max(elapsed_correct, elapsed_wrong) / max(
            min(elapsed_correct, elapsed_wrong), 1e-9
        )
        assert ratio < 10, (
            f"正确/错误密码耗时比过大,疑似非常量时间: {ratio:.2f}"
        )
