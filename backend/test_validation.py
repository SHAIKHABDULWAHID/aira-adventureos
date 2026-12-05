
from validation_engine import (
    validate_age,
    validate_weight,
    calculate_price,
    check_availability
)

print("\nTEST 1: Age validation")
print(validate_age("bungee", 14))

print("\nTEST 2: Weight validation")
print(validate_weight("bungee", 120))

print("\nTEST 3: Group price")
print(calculate_price("rafting", 9))

print("\nTEST 4: Slot availability")
print(check_availability("rafting", 9))

print("\nTEST 5: Large group")
print(check_availability("rafting", 15))