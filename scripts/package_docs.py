"""Include the player guide and license notices beside the Windows executable."""
from pathlib import Path
from shutil import copyfile, copytree


def main():
    root = Path(__file__).resolve().parents[1]
    target = root / "build" / "dist" / "CurvePilot"
    copyfile(root / "LICENSE.md", target / "LICENSE.md")
    copyfile(root / "docs" / "使用说明.md", target / "使用说明.md")
    copytree(root / "licenses", target / "licenses", dirs_exist_ok=True)


if __name__ == "__main__":
    main()
