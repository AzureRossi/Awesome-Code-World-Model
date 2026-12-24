"""GitHub Actions runner output files."""

import os


def warning(message):
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::warning::{escaped}")


def output(name, value):
    if isinstance(value, bool):
        value = str(value).lower()
    if any(char in f"{name}{value}" for char in "\r\n"):
        raise ValueError("Expected a single-line action output")
    if path := os.getenv("GITHUB_OUTPUT"):
        with open(path, "a") as stream:
            print(f"{name}={value}", file=stream)


def summary(text, *, echo=False):
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(path, "a") as stream:
            print(text, file=stream)
    elif echo:
        print(text)
