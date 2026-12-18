from os import environ
from pathlib import Path
from dataclasses import dataclass

projectIdName = "STARKBANK_PROJECT_ID"
privateKeyPathName = "STARKBANK_PRIVATE_KEY_PATH"
requiredNames = [
    projectIdName,
    privateKeyPathName,
]


@dataclass(frozen=True)
class Settings:
    projectId: str
    privateKey: str


def loadSettings():
    missingNames = [name for name in requiredNames if not environ.get(name)]
    if missingNames:
        joinedNames = ", ".join(missingNames)
        raise ValueError(f"Missing environment variables: {joinedNames}")
    return Settings(
        projectId=environ[projectIdName],
        privateKey=_readPrivateKey(environ[privateKeyPathName]),
    )


def _readPrivateKey(privateKeyPath):
    try:
        return Path(privateKeyPath).expanduser().read_text()
    except OSError as osError:
        raise ValueError(f"Could not read the private key file {privateKeyPath}: {osError.strerror}") from osError
