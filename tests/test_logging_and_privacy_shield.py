"""Offline canary tests for structured JSONL logging, PrivacyRedactionFilter, and PiiShield."""

from __future__ import annotations

import gzip
import json
import logging
import os
import time
from pathlib import Path

from src.logging_utils import (
    bind_run_context,
    create_rotating_jsonl_handler,
    prune_old_logs,
    redact_sensitive_text,
)
from src.privacy_shield import PiiShield, is_valid_luhn, is_valid_tckn, strip_sensitive_export_fields


def test_privacy_redaction_filter_jsonl_and_crlf_defense(tmp_path: Path) -> None:
    log_path = tmp_path / "logs" / "execute.jsonl"
    test_logger = logging.getLogger("test.wp12.canary")
    test_logger.propagate = False
    handler = create_rotating_jsonl_handler(log_path, max_bytes=1024 * 1024, backup_count=3)
    test_logger.addHandler(handler)
    test_logger.setLevel(logging.INFO)

    secret_email = "private.user@example.com"
    secret_api_key = "AIzaSyDummySecretKey1234567890abcdef"
    secret_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.signatureToken12345"
    secret_rpc = "at=SNlM0eSuperSecretToken&auth_key=AK_998877"
    secret_path = r"C:\Users\secretperson\Photos\pic.jpg"

    try:
        with bind_run_context(run_id="plan_canary_01", phase="execute"):
            test_logger.info(
                "Account %s failed\nFAKE_INJECTED_LINE key=%s jwt=%s rpc=%s path=%s",
                secret_email,
                secret_api_key,
                secret_jwt,
                secret_rpc,
                secret_path,
            )
    finally:
        test_logger.removeHandler(handler)
        handler.close()

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1  # CRLF injection collapsed to single JSONL entry
    record = json.loads(lines[0])
    assert record["run_id"] == "plan_canary_01"
    assert record["phase"] == "execute"
    assert record["severity_number"] == 9

    raw_file = log_path.read_text(encoding="utf-8")
    for canary in (secret_email, secret_api_key, secret_jwt, "SNlM0eSuperSecretToken", "AK_998877", "secretperson"):
        assert canary not in raw_file
    assert "[REDACTED_EMAIL]" in record["msg"]
    assert "[REDACTED_API_KEY]" in record["msg"]
    assert "[REDACTED_TOKEN]" in record["msg"]
    assert "<HOME>" in record["msg"]


def test_rotating_jsonl_gzip_and_30_day_prune(tmp_path: Path) -> None:
    logs_dir = tmp_path / "logs"
    log_path = logs_dir / "execute.jsonl"
    test_logger = logging.getLogger("test.wp12.rotate")
    test_logger.propagate = False
    handler = create_rotating_jsonl_handler(log_path, max_bytes=350, backup_count=3)
    test_logger.addHandler(handler)
    test_logger.setLevel(logging.INFO)
    try:
        for i in range(15):
            test_logger.info("Batch checkpoint entry %d with enough padding text to rotate", i)
    finally:
        test_logger.removeHandler(handler)
        handler.close()

    gz_files = list(logs_dir.glob("*.gz"))
    assert len(gz_files) >= 1
    with gzip.open(gz_files[0], "rt", encoding="utf-8") as fh:
        first_line = fh.readline()
    assert json.loads(first_line)["level"] == "INFO"

    # Verify 30-day pruning respects retention and does not touch non-log files
    stale = logs_dir / "old_execute.log"
    stale.write_text("old", encoding="utf-8")
    old_ts = time.time() - 40 * 86400
    os.utime(stale, (old_ts, old_ts))

    fresh = logs_dir / "fresh.log"
    fresh.write_text("fresh", encoding="utf-8")

    cand_cnt, _cand_bytes, del_cnt = prune_old_logs(logs_dir, retention_days=30, execute=False)
    assert cand_cnt == 1
    assert del_cnt == 0
    assert stale.exists()

    cand_cnt2, _cand_bytes2, del_cnt2 = prune_old_logs(logs_dir, retention_days=30, execute=True)
    assert cand_cnt2 == 1
    assert del_cnt2 == 1
    assert not stale.exists()
    assert fresh.exists()


def test_pii_shield_checksums_aliases_and_export_strip() -> None:
    assert is_valid_tckn("10000000146") is True
    assert is_valid_tckn("10000000147") is False
    assert is_valid_luhn("4532015112830366") is True
    assert is_valid_luhn("4532015112830367") is False

    shield = PiiShield(
        person_name_to_alias={"Ahmet Yılmaz": "PERSON_01", "Ayşe": "PERSON_02"},
        extra_deny_terms=["Moda Caddesi"],
    )
    scrubbed = shield.scrub_text(
        "Ahmet Yılmaz ve Ayşe'nin doğum günü, 34 ABC 1234, TCKN 10000000146, "
        "IBAN TR330006100519786457841326, Moda Caddesi, user@example.com"
    )
    assert "Ahmet" not in scrubbed
    assert "Ayşe" not in scrubbed
    assert "PERSON_01" in scrubbed
    assert "PERSON_02" in scrubbed
    assert "[REDACTED_PLATE]" in scrubbed
    assert "[REDACTED_TCKN]" in scrubbed
    assert "[REDACTED_IBAN]" in scrubbed
    assert "[REDACTED_PRIVATE]" in scrubbed
    assert "[REDACTED_EMAIL]" in scrubbed
    assert "user@example.com" not in redact_sensitive_text("contact user@example.com")

    diag = {
        "schema_version": 1,
        "embedding_blob": b"\x00\x01\x02",
        "centroid_blob": b"\x03\x04",
        "photos": [{"media_key": "mkey_1", "visual_summary": "private scene", "status": "analyzed"}],
    }
    cleaned = strip_sensitive_export_fields(diag)
    assert "embedding_blob" not in cleaned
    assert "centroid_blob" not in cleaned
    assert "visual_summary" not in cleaned["photos"][0]
    assert cleaned["photos"][0]["status"] == "analyzed"
