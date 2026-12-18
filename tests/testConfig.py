from pytest import raises
from utils.config import Settings, loadSettings

pemContent = "-----BEGIN EC PRIVATE KEY-----\nabc\n-----END EC PRIVATE KEY-----\n"


def testLoadSettingsReadsPrivateKeyFromFile(monkeypatch, tmp_path):
    privateKeyFile = tmp_path / "privateKey.pem"
    privateKeyFile.write_text(pemContent)
    monkeypatch.setenv("STARKBANK_PROJECT_ID", "5656565656565656")
    monkeypatch.setenv("STARKBANK_PRIVATE_KEY_PATH", str(privateKeyFile))
    assert loadSettings() == Settings(
        projectId="5656565656565656",
        privateKey=pemContent,
    )


def testLoadSettingsExpandsHomeFolderInPath(monkeypatch, tmp_path):
    (tmp_path / "privateKey.pem").write_text(pemContent)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("STARKBANK_PROJECT_ID", "5656565656565656")
    monkeypatch.setenv("STARKBANK_PRIVATE_KEY_PATH", "~/privateKey.pem")
    assert loadSettings().privateKey == pemContent


def testLoadSettingsListsEveryMissingVariable(monkeypatch):
    monkeypatch.delenv("STARKBANK_PROJECT_ID", raising=False)
    monkeypatch.delenv("STARKBANK_PRIVATE_KEY_PATH", raising=False)
    with raises(ValueError) as missingError:
        loadSettings()
    assert "STARKBANK_PROJECT_ID, STARKBANK_PRIVATE_KEY_PATH" in str(missingError.value)


def testLoadSettingsTreatsEmptyValueAsMissing(monkeypatch):
    monkeypatch.setenv("STARKBANK_PROJECT_ID", "")
    monkeypatch.setenv("STARKBANK_PRIVATE_KEY_PATH", "privateKey.pem")
    with raises(ValueError) as missingError:
        loadSettings()
    assert "STARKBANK_PROJECT_ID" in str(missingError.value)
    assert "STARKBANK_PRIVATE_KEY_PATH" not in str(missingError.value)


def testLoadSettingsNamesTheFileThatCouldNotBeRead(monkeypatch, tmp_path):
    missingFile = tmp_path / "missing.pem"
    monkeypatch.setenv("STARKBANK_PROJECT_ID", "5656565656565656")
    monkeypatch.setenv("STARKBANK_PRIVATE_KEY_PATH", str(missingFile))
    with raises(ValueError) as readError:
        loadSettings()
    assert str(missingFile) in str(readError.value)
