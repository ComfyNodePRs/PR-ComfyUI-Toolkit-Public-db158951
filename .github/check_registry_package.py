"""Check the exact CLI archive before exposing the publish credential to the next step."""
import json
from pathlib import PurePosixPath
import re
from zipfile import ZipFile

from comfy_cli.constants import NODE_ZIP_FILENAME

ROOT_FILES = {
    "__init__.py", "README.md", "pyproject.toml", "requirements.txt",
    ".gitignore", ".gitattributes", ".comfyignore", "LICENSE",
}
REQUIRED = {
    "__init__.py", "pyproject.toml", "requirements.txt", "toolkit_grsai/__init__.py",
    "toolkit_endpoint/__init__.py", "toolkit_grsai/LICENSE", "toolkit_endpoint/LICENSE",
}
PROVIDERS = {
    "GrsAISessionCredential", "OpenAIImagesProvider", "QuickRouterGPTImageProvider",
    "QuickRouterNanoBananaProvider",
}
KEY_PATTERN = re.compile(
    rb"\b(?:sk-[A-Za-z0-9_-]{18,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{28,}"
    rb"|AIza[0-9A-Za-z_-]{30,})\b|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    rb"|custom-endpoint-session:[A-Za-z0-9_-]{35,}"
)
LOCAL_PATH_PATTERN = re.compile(rb"[A-Za-z]:[\\/](?:Users|AI_WORK)[\\/]")


def check_template(data, filename):
    providers = 0
    for node in json.loads(data)["nodes"]:
        named = node.get("widgets_values_named", {})
        values = node.get("widgets_values", [])
        if node["type"] in PROVIDERS:
            if not values or values[0] != "" or named.get("api_key") != "":
                raise SystemExit(f"Provider credentials are not blank: {filename}")
            providers += 1
        if node["type"] == "LoadImage" and (not values or values[0] != "" or named.get("image") != ""):
            raise SystemExit(f"Local reference image in template: {filename}")
    if providers != 1:
        raise SystemExit(f"Expected one platform credential node: {filename}")


with ZipFile(NODE_ZIP_FILENAME) as archive:
    names = {entry.filename for entry in archive.infolist() if not entry.is_dir()}
    if missing := REQUIRED - names:
        raise SystemExit(f"Required files missing: {sorted(missing)}")

    templates = 0
    for name in sorted(names):
        path = PurePosixPath(name)
        group = path.parts[0]
        if ".." in path.parts or path.is_absolute() or not (
            name in ROOT_FILES
            or (group in {"toolkit_endpoint", "toolkit_grsai"} and (path.suffix == ".py" or path.name == "LICENSE"))
            or (group == "web" and len(path.parts) == 2 and path.suffix == ".js")
            or (group == "example_workflows" and len(path.parts) == 2 and path.suffix == ".json")
        ):
            raise SystemExit(f"Unexpected file in release archive: {name}")
        data = archive.read(name)
        if KEY_PATTERN.search(data) or LOCAL_PATH_PATTERN.search(data):
            raise SystemExit(f"Sensitive-looking value in release archive: {name}")
        if group == "example_workflows":
            check_template(data, name)
            templates += 1
    if templates < 22:
        raise SystemExit(f"Expected at least 22 templates, found {templates}")

print(f"Validated {len(names)} distributable files and {templates} sanitized workflows.")
