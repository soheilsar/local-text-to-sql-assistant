"""Single source of truth: which questions are development questions.

Phase 8: every question that has been seen and analysed is development data. The new held-out
set does not exist yet; it is written after the prompt is frozen (see docs/test_sets.md).
"""
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS
from dev2_tests import DEV2_TESTS
from sealed_tests import SEALED_TESTS
from sealed2_tests import SEALED2_TESTS

PARTS = {
    "dev": DEV_TESTS,
    "heldout_old": HELDOUT_TESTS,
    "dev2": DEV2_TESTS,
    "sealed": SEALED_TESTS,
    "sealed2": SEALED2_TESTS,
}
DEV = [t for part in PARTS.values() for t in part]