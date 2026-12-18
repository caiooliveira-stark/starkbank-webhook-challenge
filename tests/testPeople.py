from re import fullmatch
from utils.people import generateCpf, generatePerson


def testGenerateCpfHasFormattedMask():
    assert fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", generateCpf())


def testGenerateCpfPassesChecksumAndRejectsRepeatedDigits():
    for _ in range(500):
        digits = [int(character) for character in generateCpf() if character.isdigit()]
        assert len(set(digits)) > 1
        assert digits[9] == _expectedCheckDigit(digits[:9])
        assert digits[10] == _expectedCheckDigit(digits[:10])


def testGeneratePersonHasNameAndTaxId():
    person = generatePerson()
    assert len(person["name"].split(" ")) == 2
    assert fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", person["taxId"])


def _expectedCheckDigit(digits):
    # Independent form of the CPF rule: 11 minus the weighted sum modulo 11, or 0 when the remainder is 0 or 1
    weights = range(len(digits) + 1, 1, -1)
    weightedSum = sum(digit * weight for digit, weight in zip(digits, weights))
    remainder = weightedSum % 11
    return 0 if remainder < 2 else 11 - remainder
