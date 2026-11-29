from evaluate import evaluate, save_records
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS

for name, tests in [("dev", DEV_TESTS), ("heldout", HELDOUT_TESTS)]:
    for retries in (0,):          # retries=2 gave no gain at 1.7B and doubles the run time
        print(f"=== {name}, retries={retries} ===")
        records = evaluate(tests, retries)
        print("saved:", save_records(records, f"{name}_r{retries}"))
