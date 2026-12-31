"""CLI: python -m picomath "calc 1/3+1/6"  (or no argument for a prompt)."""
import sys

from .service import run


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("Type a command (help) or plain math. Ctrl-C to quit.")
        while True:
            try:
                line = input(">>> ").strip()
            except EOFError:
                break
            if line:
                try:
                    print(run(line))
                except Exception as ex:
                    print(f"Error: {ex}")
        return 0
    text = " ".join(argv)
    try:
        print(run(text))
    except Exception as ex:
        print(f"Error: {ex}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
