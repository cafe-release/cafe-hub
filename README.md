# cafe-hub

`cafe-hub` is a lightweight single-port hub for browsing local `.h5ad` datasets and opening them with `cellxgene`.

## Install

Install from PyPI:

```bash
pip install cafe-hub
```

Install from source:

```bash
git clone https://github.com/HuangDDU/cafe-hub.git
cd cafe-hub
python -m pip install .
```

Build the React frontend before installing from a fresh source checkout:

```bash
cd frontend
npm install
npm run build
cd ..
python -m pip install .
```

## CSV Catalog

Use a CSV file to describe datasets:

```csv
name,id,cell_num,gene_num,description,file_path,preview_path,category
BoneMarrow,102,5780,27876,Mouse bone marrow,/data/bone.h5ad,/data/bone.png,public
```

Required column: `file_path`.

Recommended columns: `name`, `id`, `cell_num`, `gene_num`, `description`, `preview_path`, `category`.

## Usage

Run with the bundled `dataset.csv`:

```bash
cafe-hub serve --port 5025
```

Run with a custom CSV catalog:

```bash
cafe-hub serve --catalog /path/to/dataset.csv --port 5025
```

Run by scanning a directory:

```bash
cafe-hub serve --data /path/to/h5ad --port 5025
```

Use a specific `cellxgene` executable:

```bash
cafe-hub serve --catalog /path/to/dataset.csv --cellxgene /path/to/cellxgene --port 5025
```
