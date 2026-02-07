# mediawiki-simple-sync

A small Python tool to sync MediaWiki pages between a wiki (e.g. [wiki.resonite.com](https://wiki.resonite.com)) and local files. You choose which pages to track in a JSON config, then pull from or push to the wiki.

---

## AI-generated project

**This project was created and maintained with the help of AI (e.g. Cursor, LLM-based assistants).** The code and documentation may contain mistakes or not suit your environment. Review and test before use; you are responsible for how you use this software (see [License & disclaimer](#license--disclaimer) below).

---

## Features

- **Sync**: Pull pages from the wiki to local `.mediawiki` (and CSS) files, or push local changes to the wiki.
- **Configurable page list**: `wiki_pages.json` defines which pages are synced and which are pull-only (never pushed).
- **CLI**: Commands for sync (`pull` / `push` / `sync`), and for managing the page list (`page`, `forbidden`).
- **.env support**: Wiki URL, credentials, and paths via environment or a `.env` file.

---

## Requirements

- Python 3.10+
- [mwclient](https://github.com/mwclient/mwclient), [python-dotenv](https://github.com/theskumar/python-dotenv) (see `requirements.txt`)

---

## Installation

1. Clone or download this repository.

2. Use a virtual environment (recommended):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set your wiki URL and, for push, credentials:

   ```bash
   cp .env.example .env
   # Edit .env: WIKI_HOST, WIKI_USER, WIKI_PASSWORD, etc.
   ```

4. Ensure `wiki_pages.json` exists and contains at least `"target_pages": []` (and optionally `"push_forbidden": []`). The repo includes an example.

---

## Configuration

### Environment (`.env` or env vars)

| Variable         | Description                                      | Default          |
|------------------|--------------------------------------------------|------------------|
| `WIKI_HOST`      | Wiki host (e.g. `wiki.resonite.com`)             | `wiki.resonite.com` |
| `WIKI_PATH`      | Wiki path                                        | `/`              |
| `WIKI_USER`      | Username (needed for push)                       | —                |
| `WIKI_PASSWORD`   | Password or bot password (needed for push)      | —                |
| `WIKI_ROOT`      | Local directory for synced files (relative to script) | `wiki`     |
| `WIKI_PAGES_FILE`| Path to the page-list JSON                      | `wiki_pages.json`|

### Page list (`wiki_pages.json`)

- **`target_pages`**: List of full wiki page titles to sync (e.g. `"Main_Page/Sandbox"`, `"Template:Main_Page/header"`).
- **`push_forbidden`**: List of titles that are only ever pulled, never pushed (e.g. to avoid overwriting shared CSS).

Add/remove entries by hand or with the CLI (see [Usage](#usage)).

---

## Usage

Run the script from the project root:

```bash
python wiki_sync.py --help
```

### Sync with the wiki

- **Pull** (download from wiki to local):

  ```bash
  wiki_sync sync pull
  ```

- **Push** (upload local files to wiki; requires login in `.env`):

  ```bash
  wiki_sync sync push
  ```

- **Sync** (pull then push, with prompts on conflicts):

  ```bash
  wiki_sync sync sync
  ```

Options: `-n` / `--dry-run` (no writes), `-v` / `--verbose` (show diffs).

### Manage the page list

- **List target pages:**

  ```bash
  wiki_sync page
  ```

- **Add a page:**

  ```bash
  wiki_sync page --add "DYK fact/Some title"
  ```

- **Remove a page:**

  ```bash
  wiki_sync page --remove "Some/Page"
  ```

- **List push-forbidden pages:**

  ```bash
  wiki_sync forbidden
  ```

- **Add/remove from push-forbidden:**

  ```bash
  wiki_sync forbidden --add "MediaWiki:Common.css"
  wiki_sync forbidden --remove "MediaWiki:Common.css"
  ```

### Discover local pages

If you create new `.mediawiki` or `.css` files under the wiki directory (e.g. `wiki/DYK fact/My new fact.mediawiki`), run **discover** to add them to `target_pages` so they are included in sync:

```bash
wiki_sync discover
```

Use `-n` / `--dry-run` to only list what would be added:

```bash
wiki_sync discover -n
```

Path-to-title rules match the rest of the tool: e.g. `wiki/DYK fact/Foo.mediawiki` → `DYK fact/Foo`, `wiki/Template/Bar.mediawiki` → `Template:Bar`.

---

## Project layout

```
wiki/
├── wiki_sync.py      # Main script
├── wiki_pages.json   # Page list (target_pages, push_forbidden)
├── .env              # Your config (create from .env.example; do not commit)
├── .env.example      # Example env vars
├── requirements.txt
└── wiki/             # Local copy of synced pages (default WIKI_ROOT)
    ├── Main_Page/
    ├── Template/
    └── …
```

---

## License & disclaimer

This project is provided under the **MIT License**. See the [LICENSE](LICENSE) file for the full text.

**Disclaimer:** You are **personally responsible** for how you use this code. The authors and contributors (including any AI systems used in the creation of this project) do not guarantee correctness, security, or fitness for any purpose. Use at your own risk. When syncing to a live wiki, ensure you have permission to edit and that you understand the impact of push operations (e.g. overwriting remote content).

---

## License (MIT)

Copyright (c) 2025

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
