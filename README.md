fpathlib
========

A Python package for adding metadata to file paths.

`fpathlib` combines file paths with the metadata encoded in their names. It
does this with an f-string-like path pattern -- `FPath` -- whose
`{variable}` fields are captured out of every matching path on disk.

```python
from fpathlib import expand

# Given files like data/tr1/output/0/job2.log, data/tr2/output/1/job0.log, ...
expanded = expand("data/tr{trajectory:d}/output/{replica:d}/job{job:d}.log")

for path in expanded:
    print(path, path.metadata)
# data/tr1/output/0/job2.log {'trajectory': 1, 'replica': 0, 'job': 2}
# data/tr2/output/1/job0.log {'trajectory': 2, 'replica': 1, 'job': 0}
```

Combine the metadata for every matched path into a single table:

```python
df = expanded.to_polars()
```

`fpathlib.ext.polars` goes a step further: it wraps `polars`'s own
`read_csv`/`scan_csv`/`read_txt`/`scan_txt` so that an expandable path
pattern is accepted directly, and the resulting DataFrame or LazyFrame comes
back with the metadata already joined in.

```python
import fpathlib.ext.polars as pl

df = pl.read_csv(
    "data/tr{trajectory:d}/output/{replica:d}/job{job:d}.log",
    has_header=False,
)
# df has columns "column_1", ..., plus "trajectory", "replica", "job"
```

When a pattern matches several files, rows come back in no particular
order: rows from different files can be mixed together, and lines from one
file can be out of order. Pass `maintain_order="left"` to keep rows file by
file and line by line, or sort by the captured fields afterwards.

Installation
------------

```shell
pip install fpathlib
```

The `fpathlib.ext.polars` extension additionally requires `polars` 1.25.2
or later, which is not installed by `fpathlib` itself:

```shell
pip install "polars>=1.25.2"
```

Documentation
-------------

Full API documentation is in `docs/`; build it locally with
`scripts/docs.sh` (requires the `dev` extras: `pip install -e .[dev]`).
