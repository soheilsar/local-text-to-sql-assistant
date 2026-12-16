"""The sample data, shared by every backend. Same seed and same random-call order, so same rows."""
import random

NAMES = ["Ali", "Sara", "Reza", "Mina", "Omid", "Nima", "Hana", "Kian", "Leila", "Arash",
         "Dara", "Roya", "Sina", "Tara", "Babak", "Neda", "Farid", "Yasi", "Pouya", "Elham"]
DEPARTMENTS = ["Retail", "Online", "Wholesale"]
PRODUCTS = ["Laptop", "Phone", "Tablet", "Monitor", "Keyboard"]
N_SALES = 400


def generate(seed=42):
    """Returns (employees, sales).
    employees: (employee_id, name, department); sales: (employee_id, product, amount, sale_date)."""
    rng = random.Random(seed)
    employees = [(i, name, rng.choice(DEPARTMENTS)) for i, name in enumerate(NAMES, 1)]
    sales = [(rng.randint(1, len(NAMES)), rng.choice(PRODUCTS),
              round(rng.uniform(50, 2000), 2),
              f"2026-{rng.randint(1, 10):02d}-{rng.randint(1, 28):02d}")
             for _ in range(N_SALES)]
    return employees, sales