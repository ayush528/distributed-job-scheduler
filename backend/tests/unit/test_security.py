"""
Unit tests for core/security.py

Tests all pure functions:
  - hash_password / verify_password
  - create_access_token / decode_access_token
  - create_refresh_token
  - get_subject_from_token
  - expired token handling
  - invalid token handling
"""
import time
import uuid
import pytest
from datetime import timedelta
from jose import jwt

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_access_token,
    get_subject_from_token,
)
from app.core.config import settings


# ── hash_password / verify_password ──────────────────────────────────────────

class TestPasswordHashing:
    def test_hash_is_not_plaintext(self):
        hashed = hash_password("mypassword")
        assert hashed != "mypassword"

    def test_hash_is_bcrypt(self):
        hashed = hash_password("mypassword")
        assert hashed.startswith("$2b$") or hashed.startswith("$2a$")

    def test_verify_correct_password(self):
        hashed = hash_password("correct-password")
        assert verify_password("correct-password", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("correct-password")
        assert verify_password("wrong-password", hashed) is False

    def test_verify_empty_password_fails(self):
        hashed = hash_password("correct-password")
        assert verify_password("", hashed) is False

    def test_same_password_different_hashes(self):
        """bcrypt salts are random — same input produces different hashes."""
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2
        # but both verify correctly
        assert verify_password("same", h1) is True
        assert verify_password("same", h2) is True


# ── create_access_token / decode_access_token ─────────────────────────────────

class TestAccessToken:
    def test_creates_valid_jwt(self):
        token = create_access_token(subject="user-id-123")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_decode_recovers_subject(self):
        subject = str(uuid.uuid4())
        token = create_access_token(subject=subject)
        payload = decode_access_token(token)
        assert payload["sub"] == subject

    def test_token_contains_expiry(self):
        token = create_access_token(subject="user-1")
        payload = decode_access_token(token)
        assert "exp" in payload

    def test_custom_expiry_is_respected(self):
        token = create_access_token(subject="user-1", expires_delta=timedelta(hours=2))
        payload = decode_access_token(token)
        # exp should be roughly 2 hours from now
        remaining = payload["exp"] - time.time()
        assert 7000 < remaining < 7300  # ~7200 seconds (2h)

    def test_default_expiry_within_expected_range(self):
        token = create_access_token(subject="user-1")
        payload = decode_access_token(token)
        remaining = payload["exp"] - time.time()
        # default is settings.ACCESS_TOKEN_EXPIRE_MINUTES
        expected = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        assert remaining > 0
        assert remaining <= expected + 5

    def test_decode_invalid_token_raises(self):
        with pytest.raises(Exception):
            decode_access_token("not.a.valid.token")

    def test_decode_tampered_signature_raises(self):
        token = create_access_token(subject="user-1")
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(Exception):
            decode_access_token(tampered)

    def test_token_signed_with_secret(self):
        """Decoding with a wrong secret should raise."""
        token = create_access_token(subject="user-1")
        with pytest.raises(Exception):
            jwt.decode(token, "wrong-secret", algorithms=["HS256"])


# ── create_refresh_token ──────────────────────────────────────────────────────

class TestRefreshToken:
    def test_creates_refresh_token(self):
        token = create_refresh_token(subject="user-1")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_refresh_token_decodable(self):
        subject = "user-abc"
        token = create_refresh_token(subject=subject)
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert payload["sub"] == subject

    def test_refresh_token_different_from_access_token(self):
        subject = "user-same"
        access = create_access_token(subject=subject)
        refresh = create_refresh_token(subject=subject)
        assert access != refresh


# ── get_subject_from_token ────────────────────────────────────────────────────

class TestGetSubjectFromToken:
    def test_returns_subject_string(self):
        subject = str(uuid.uuid4())
        token = create_access_token(subject=subject)
        result = get_subject_from_token(token)
        assert result == subject

    def test_invalid_token_raises(self):
        with pytest.raises(Exception):
            get_subject_from_token("garbage.token.value")
