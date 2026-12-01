"""Backward-compatible entry point for the offline evaluation demo."""
from evaluate import evaluate, markdown


if __name__ == "__main__":
    report, json_path, md_path = evaluate(offline=True)
    print(markdown(report))
    print(f"JSON: {json_path}\nMarkdown: {md_path}")
