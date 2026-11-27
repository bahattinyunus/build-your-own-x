# Contributing to Build Your Own X

Contributions are welcome! Follow these guidelines to keep `README.md`, the interactive web explorer (`docs/`), and the CLI (`scripts/byox_cli.py`) clean and in sync.

## Adding a Tutorial

1. Find the right category in `README.md` (or add to `#### Uncategorized` if none fits).
2. Add your entry in alphabetical order by programming language using the standard format:
   ```markdown
   * [**Language**: _Tutorial Title_](https://example.com/tutorial)
   ```
   For video tutorials, append `[video]` on the **same line**:
   ```markdown
   * [**Python**: _Build a Toy Compiler_](https://www.youtube.com/watch?v=...) [video]
   ```
3. Regenerate the structured JSON dataset and validate formatting:
   ```bash
   python scripts/build_data.py
   python scripts/build_data.py --check --strict
   ```
4. Run the test suite:
   ```bash
   python -m unittest discover -s tests -v
   ```

## Using the CLI Explorer

```bash
# Search tutorials by keyword and language
python scripts/byox_cli.py search compiler --lang rust

# Pick a random tutorial to build today
python scripts/byox_cli.py random --lang python --article

# View repository statistics
python scripts/byox_cli.py stats

# List categories sorted by tutorial count
python scripts/byox_cli.py categories --sort count
```

## Previewing the Interactive Web Explorer Locally

Serve the `docs/` directory with Python's built-in HTTP server:

```bash
python -m http.server 8000 --directory docs
```

Then open `http://localhost:8000` in your browser. To publish on GitHub Pages, set **Settings → Pages → Source** to **Deploy from a branch** (`master` / `/docs`).
