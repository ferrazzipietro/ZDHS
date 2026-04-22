# Zotero Report Processor

This script processes a Zotero HTML report, downloads attachment images from Dropbox, embeds them in the report, and writes a final cleaned HTML file.

## Requirements

- Python 3.9+
- Python packages:
	- `dropbox`
	- `beautifulsoup4`
	- `pillow`
	- `python-dotenv`

Install dependencies:

```bash
pip install dropbox beautifulsoup4 pillow python-dotenv
```

## Secrets (.env)

Create a `.env` file in the project root:

```env
DROPBOX_ACCESS_TOKEN=your_dropbox_access_token_here
```

## Usage

Run the script with required parameters:

```bash
python zotero.py \
	--html-report-path "Report di Zotero_V1_3.11.html" \
	--dropbox-folder "/tesi Nadir Doglione/3. Regesto delle fonti iconografiche/CollegamentoZOTERO_cartella_definitivi/"
```

Optional parameters:

- `--max-size-images` (default: `500`)
- `--tmp-file-path` (default: `modified_report_tmp.html`)
- `--final-report-path` (default: `FINAL_REPORT.html`)
