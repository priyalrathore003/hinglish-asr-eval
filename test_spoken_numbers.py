import pytest
from spoken_numbers import parse_spoken_numbers

def test_simple():
    assert parse_spoken_numbers("four thousand two hundred rupees") == "4200 rupees"

def test_bigger():
    assert parse_spoken_numbers("sixteen thousand eight hundred forty rupees") == "16840 rupees"

def test_small():
    assert parse_spoken_numbers("twelve thousand five hundred") == "12500"

def test_digit_string_reading():
    assert parse_spoken_numbers("nine two seven four one three") == "927413"

def test_hindi_digit_string():
    assert parse_spoken_numbers("nau do saat char ek teen") == "927413"

def test_mixed_sentence():
    out = parse_spoken_numbers("account number nau do saat char ek teen please")
    assert out == "account number 927413 please"

def test_mixed_english_hindi_digit_run():
    # a run can mix english and hindi digit words and still read as digits
    assert parse_spoken_numbers("nine do seven char one teen") == "927413"

def test_composed_not_confused_with_digit_run():
    # "twelve thousand five hundred" is a composed number, not six separate digits
    out = parse_spoken_numbers("your outstanding balance is twelve thousand five hundred sahi hai na")
    assert out == "your outstanding balance is 12500 sahi hai na"

def test_idempotent_on_existing_digits():
    s = "your account is 927413 and balance is 4200"
    assert parse_spoken_numbers(s) == s

def test_no_numbers_untouched():
    assert parse_spoken_numbers("aapne phone nahi uthaya") == "aapne phone nahi uthaya"

def test_single_small_number():
    assert parse_spoken_numbers("teen EMI bounce ho chuki hain") == "3 EMI bounce ho chuki hain"

def test_zero_oh():
    assert parse_spoken_numbers("account number zero one two") == "account number 012"
    assert parse_spoken_numbers("account number oh one two") == "account number 012"

def test_final_reminder_no_numbers():
    assert parse_spoken_numbers("ye final reminder hai") == "ye final reminder hai"

def test_case_insensitive():
    assert parse_spoken_numbers("Four Thousand Two Hundred") == "4200"
