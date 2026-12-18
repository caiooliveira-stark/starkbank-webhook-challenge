from random import choice, randint

firstNames = [
    "Ana",
    "Bruno",
    "Carla",
    "Daniel",
    "Eduarda",
    "Felipe",
    "Giovana",
    "Henrique",
    "Isabela",
    "Joao",
    "Larissa",
    "Marcos",
]
lastNames = [
    "Almeida",
    "Barbosa",
    "Cardoso",
    "Dias",
    "Ferreira",
    "Gomes",
    "Lima",
    "Martins",
    "Oliveira",
    "Ribeiro",
    "Silva",
    "Souza",
]


def generatePerson():
    return {
        "name": f"{choice(firstNames)} {choice(lastNames)}",
        "taxId": generateCpf(),
    }


def generateCpf():
    baseDigits = _randomBaseDigits()
    firstCheckDigit = _checkDigit(baseDigits)
    secondCheckDigit = _checkDigit(baseDigits + [firstCheckDigit])
    cpf = "".join(str(digit) for digit in baseDigits + [firstCheckDigit, secondCheckDigit])
    return f"{cpf[0:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:11]}"


def _randomBaseDigits():
    baseDigits = [randint(0, 9) for _ in range(9)]
    if len(set(baseDigits)) == 1:
        return _randomBaseDigits()
    return baseDigits


def _checkDigit(digits):
    firstWeight = len(digits) + 1
    weightedSum = sum(digit * weight for digit, weight in zip(digits, range(firstWeight, 1, -1)))
    remainder = weightedSum * 10 % 11
    return 0 if remainder == 10 else remainder
