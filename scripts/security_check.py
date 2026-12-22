import re
import subprocess
import sys
from pathlib import Path


PATTERNS = [
    (
        "Private key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ),
    (
        "AWS access key",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    ),
    (
        "Hardcoded credential assignment",
        re.compile(
            r"""(?i)\b(?:password|secret|api_key|access_token)\s*[:=]\s*["'][^"']{12,}["']"""
        ),
    ),
]

EXCLUDED = {
    "scripts/security_check.py",
}


def main():
    result = subprocess.run(
        ["git", "ls-files"],
        capture_output=True,
        text=True,
        check=True,
    )

    files = result.stdout.splitlines()
    findings = []

    for filename in files:
        path = Path(filename)

        if filename in EXCLUDED:
            continue

        if path.name == ".env.example":
            pass
        elif path.name == ".env" or path.name.startswith(".env."):
            findings.append((filename, "Tracked environment file"))
            continue

        if not path.is_file():
            continue

        try:
            content = path.read_text(errors="ignore")
        except OSError:
            continue

        for label, pattern in PATTERNS:
            if pattern.search(content):
                findings.append((filename, label))

    if findings:
        print("SECURITY SCAN FAILED")
        for filename, label in findings:
            print(f"- {filename}: {label}")
        return 1

    print(f"Security scan passed: {len(files)} tracked files checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
