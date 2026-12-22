import re
import tarfile
from pathlib import Path

import pytest

import fpathlib
from fpathlib.ext import polars as pl

testcases = sorted((Path(__file__).parent / "testcases").glob("*.tgz"))


@pytest.fixture
def testcase(tmp_path, request):
    fname = request.param
    with tarfile.open(fname, "r:gz") as tar:
        tar.extractall(tmp_path, filter="data")
    return tmp_path / Path(fname).stem


def _count_lines(path):
    with open(path, "rb") as f:
        return sum(1 for _ in f)


def _expected(testcase, glob_pattern, name_pattern, exclude_suffix=None):
    """
    Independently derive the expected row count and unique metadata values
    by walking the extracted testcase on disk, rather than hardcoding
    numbers tied to the current fixture contents (see TODO.txt).
    """

    regex = re.compile(name_pattern)
    total_lines = 0
    uniques = {}

    for path in testcase.glob(glob_pattern):
        if exclude_suffix and path.name.endswith(exclude_suffix):
            continue

        rel = str(path.relative_to(testcase))
        match = regex.search(rel)
        assert match, rel

        for key, value in match.groupdict().items():
            uniques.setdefault(key, set()).add(int(value))

        total_lines += _count_lines(path)

    return total_lines, {key: len(values) for key, values in uniques.items()}


@pytest.mark.parametrize("testcase", testcases, indirect=True)
def test_read_csv(testcase):
    expected_lines, expected_uniques = _expected(
        testcase,
        "tr*/output/*/job*.*.sort.log",
        r"tr(?P<trajectory>\d+)/output/(?P<condition>\d+)/job(?P<job>\d+)\.\d+\.sort\.log$",
    )

    df = pl.read_csv(
        testcase / "tr{trajectory:d}/output/{condition:d}/job{job:d}.{condition:d}.sort.log",
        has_header=False,
    )

    assert type(df) == pl.DataFrame
    assert df.select(pl.len()).item() == expected_lines
    assert (
        df.select(pl.col("trajectory").unique().len()).item()
        == expected_uniques["trajectory"]
    )
    assert (
        df.select(pl.col("condition").unique().len()).item()
        == expected_uniques["condition"]
    )
    assert df.select(pl.col("job").unique().len()).item() == expected_uniques["job"]


@pytest.mark.parametrize("testcase", testcases, indirect=True)
def test_read_txt(testcase):
    expected_lines, expected_uniques = _expected(
        testcase,
        "tr*/output/*/job*.*.sort.log",
        r"tr(?P<trajectory>\d+)/output/(?P<replica>\d+)/job(?P<job>\d+)\.\d+\.sort\.log$",
    )

    df = pl.read_txt(
        testcase / "tr{trajectory:d}/output/{replica:d}/job{job:d}.{replica:d}.sort.log",
        has_header=False,
        separator=r"\s+",
    )

    assert type(df) == pl.DataFrame
    assert df.select(pl.len()).item() == expected_lines
    assert (
        df.select(pl.col("trajectory").unique().len()).item()
        == expected_uniques["trajectory"]
    )
    assert (
        df.select(pl.col("replica").unique().len()).item()
        == expected_uniques["replica"]
    )
    assert df.select(pl.col("job").unique().len()).item() == expected_uniques["job"]


@pytest.mark.parametrize("testcase", testcases, indirect=True)
def test_scan_csv(testcase):
    expected_lines, expected_uniques = _expected(
        testcase,
        "tr*/output/*/job*.*.log",
        r"tr(?P<trajectory>\d+)/output/(?P<replica>\d+)/job(?P<job>\d+)\.\d+\.log$",
        exclude_suffix=".sort.log",
    )

    df = pl.scan_csv(
        testcase / "tr{trajectory:d}/output/{replica:d}/job{job:d}.{replica:d}.log",
        exclude_path_patterns="*.sort.log",
        has_header=False,
    )

    assert type(df) == pl.LazyFrame
    assert df.select(pl.len()).collect().item() == expected_lines
    assert (
        df.select(pl.col("trajectory").unique().len()).collect().item()
        == expected_uniques["trajectory"]
    )
    assert (
        df.select(pl.col("replica").unique().len()).collect().item()
        == expected_uniques["replica"]
    )
    assert (
        df.select(pl.col("job").unique().len()).collect().item()
        == expected_uniques["job"]
    )

    expected_lines, expected_uniques = _expected(
        testcase,
        "tr*/output/*/job*.*.sort.log",
        r"tr(?P<trajectory>\d+)/output/(?P<condition>\d+)/job(?P<job>\d+)\.\d+\.sort\.log$",
    )

    df = pl.scan_csv(
        testcase / "tr{trajectory:d}/output/{condition:d}/job{job:d}.{condition:d}.sort.log",
        has_header=False,
    )

    assert type(df) == pl.LazyFrame
    assert df.select(pl.len()).collect().item() == expected_lines
    assert (
        df.select(pl.col("trajectory").unique().len()).collect().item()
        == expected_uniques["trajectory"]
    )
    assert (
        df.select(pl.col("condition").unique().len()).collect().item()
        == expected_uniques["condition"]
    )
    assert (
        df.select(pl.col("job").unique().len()).collect().item()
        == expected_uniques["job"]
    )


@pytest.mark.parametrize("testcase", testcases, indirect=True)
def test_scan_txt(testcase):
    expected_lines, expected_uniques = _expected(
        testcase,
        "tr*/output/*/job*.*.sort.log",
        r"tr(?P<trajectory>\d+)/output/(?P<replica>\d+)/job(?P<job>\d+)\.\d+\.sort\.log$",
    )

    df = pl.scan_txt(
        testcase / "tr{trajectory:d}/output/{replica:d}/job{job:d}.{replica:d}.sort.log",
        has_header=False,
        separator=r"\s+",
    )
    assert type(df) == pl.LazyFrame
    assert df.select(pl.len()).collect().item() == expected_lines
    assert (
        df.select(pl.col("trajectory").unique().len()).collect().item()
        == expected_uniques["trajectory"]
    )
    assert (
        df.select(pl.col("replica").unique().len()).collect().item()
        == expected_uniques["replica"]
    )
    assert (
        df.select(pl.col("job").unique().len()).collect().item()
        == expected_uniques["job"]
    )


class TestIncludeFilePaths:
    def test_scan_csv_omits_fname_by_default(self, tmp_path):
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "x.csv").write_text("a,b,c\n")
        (tmp_path / "tr2").mkdir()
        (tmp_path / "tr2" / "x.csv").write_text("d,e,f\n")

        df = pl.scan_csv(
            str(tmp_path / "tr{n:d}/x.csv"), has_header=False
        ).collect()
        assert "fname" not in df.columns

    def test_scan_csv_include_file_paths(self, tmp_path):
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "x.csv").write_text("a,b,c\n")
        (tmp_path / "tr2").mkdir()
        (tmp_path / "tr2" / "x.csv").write_text("d,e,f\n")

        df = pl.scan_csv(
            str(tmp_path / "tr{n:d}/x.csv"),
            has_header=False,
            include_file_paths="source_file",
        ).collect()
        assert "source_file" in df.columns
        assert "fname" not in df.columns
        assert set(df["source_file"]) == {
            str(tmp_path / "tr1" / "x.csv"),
            str(tmp_path / "tr2" / "x.csv"),
        }

    def test_scan_parquet_include_file_paths(self, tmp_path):
        (tmp_path / "tr1").mkdir()
        pl.DataFrame({"x": [1]}).write_parquet(tmp_path / "tr1" / "x.parquet")
        (tmp_path / "tr2").mkdir()
        pl.DataFrame({"x": [2]}).write_parquet(tmp_path / "tr2" / "x.parquet")

        df = pl.scan_parquet(str(tmp_path / "tr{n:d}/x.parquet")).collect()
        assert "fname" not in df.columns

        df2 = pl.scan_parquet(
            str(tmp_path / "tr{n:d}/x.parquet"), include_file_paths="source_file"
        ).collect()
        assert "source_file" in df2.columns

    def test_scan_txt_include_file_paths(self, tmp_path):
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "x.log").write_text("a b c\n")
        (tmp_path / "tr2").mkdir()
        (tmp_path / "tr2" / "x.log").write_text("d e f\n")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}/x.log"), separator=" ", has_header=False
        ).collect()
        assert "fname" not in df.columns

        df2 = pl.scan_txt(
            str(tmp_path / "tr{n:d}/x.log"),
            separator=" ",
            has_header=False,
            include_file_paths="source_file",
        ).collect()
        assert "source_file" in df2.columns

    def test_include_file_paths_named_fname_is_not_lost(self, tmp_path):
        # include_file_paths="fname" used to silently vanish: aliasing
        # "fname" -> "fname" was a no-op, so join_metadata's unconditional
        # drop("fname") deleted the caller's only copy. The internal join
        # key is now reserved as "_fname" specifically so this can't happen.
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "x.log").write_text("a b c\n")
        (tmp_path / "tr2").mkdir()
        (tmp_path / "tr2" / "x.log").write_text("d e f\n")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}/x.log"),
            separator=" ",
            has_header=False,
            include_file_paths="fname",
        ).collect()

        assert "fname" in df.columns
        assert "_fname" not in df.columns
        assert set(df["fname"]) == {
            str(tmp_path / "tr1" / "x.log"),
            str(tmp_path / "tr2" / "x.log"),
        }

    def test_fname_not_leaked_for_non_expandable_input(self, tmp_path):
        # join_metadata (which normally drops the internal "_fname") never
        # runs for non-expandable input (a literal path or plain glob --
        # no metadata to join), so scan_csv/scan_parquet/scan_txt have to
        # drop it themselves in that case instead.
        (tmp_path / "x.csv").write_text("a,b,c\n")
        (tmp_path / "x.log").write_text("a b c\n")

        df_csv = pl.scan_csv(str(tmp_path / "x.csv"), has_header=False).collect()
        assert "_fname" not in df_csv.columns

        df_txt = pl.scan_txt(
            str(tmp_path / "x.log"), separator=" ", has_header=False
        ).collect()
        assert "_fname" not in df_txt.columns

    def test_capture_named_fname_is_rejected(self, tmp_path):
        # Used to return 0 rows silently: the capture overwrote the path
        # that the metadata join is keyed on.
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "x.csv").write_text("a,b,c\n")

        with pytest.raises(ValueError, match="reserved"):
            pl.read_csv(str(tmp_path / "data/{fname}"), has_header=False)

    def test_include_file_paths_works_for_non_expandable_input(self, tmp_path):
        (tmp_path / "x.csv").write_text("a,b,c\n")

        df = pl.scan_csv(
            str(tmp_path / "x.csv"), has_header=False, include_file_paths="source"
        ).collect()

        assert "source" in df.columns
        assert "_fname" not in df.columns
        assert df["source"].item() == str(tmp_path / "x.csv")


class TestExcludeDirs:
    def _tree(self, tmp_path):
        # polars reads a directory as the files inside it, so "sub" used to
        # be read too, and its 3-column file broke the read.
        (tmp_path / "x1.csv").write_text("a,b\n1,2\n")
        (tmp_path / "x2.csv").write_text("a,b\n3,4\n")
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "x3.csv").write_text("a,b,c\n5,6,7\n")

    def test_read_csv_skips_directories(self, tmp_path):
        self._tree(tmp_path)
        df = pl.read_csv(str(tmp_path / "{name}"))
        assert sorted(df["name"]) == ["x1.csv", "x2.csv"]
        assert sorted(df["a"]) == [1, 3]

    def test_read_txt_skips_directories(self, tmp_path):
        self._tree(tmp_path)
        df = pl.read_txt(str(tmp_path / "{name}"), separator=",")
        assert sorted(df["name"].unique()) == ["x1.csv", "x2.csv"]
        assert df.height == 4

    def test_unparsable_directory_is_skipped(self, tmp_path):
        # Core expand() raises "metadata not found" for trX.csv; it is a
        # directory, so ext.polars drops it before that check.
        (tmp_path / "tr1.csv").write_text("a,b\n1,2\n")
        (tmp_path / "trX.csv").mkdir()
        df = pl.read_csv(str(tmp_path / "tr{n:d}.csv"))
        assert df["n"].to_list() == [1]

    def test_unparsable_file_still_raises(self, tmp_path):
        (tmp_path / "tr1.csv").write_text("a,b\n1,2\n")
        (tmp_path / "trX.csv").write_text("a,b\n3,4\n")
        with pytest.raises(AttributeError, match="metadata not found"):
            pl.read_csv(str(tmp_path / "tr{n:d}.csv"))

    def test_require_metadata_false_keeps_unparsable_file(self, tmp_path):
        (tmp_path / "tr1.csv").write_text("a,b\n1,2\n")
        (tmp_path / "trX.csv").write_text("a,b\n3,4\n")
        df = pl.read_csv(str(tmp_path / "tr{n:d}.csv"), require_metadata=False)
        assert sorted(df["a"]) == [1, 3]

    def test_only_directories_raises(self, tmp_path):
        (tmp_path / "tr1.csv").mkdir()
        with pytest.raises(IOError, match="no paths found"):
            pl.read_csv(str(tmp_path / "tr{n:d}.csv"))

    def test_exclude_dirs_false_reads_directories(self, tmp_path):
        self._tree(tmp_path)
        with pytest.raises(Exception):
            pl.read_csv(str(tmp_path / "{name}"), exclude_dirs=False)

    def test_exclude_dirs_not_passed_to_polars_for_plain_path(self, tmp_path):
        self._tree(tmp_path)
        df = pl.read_csv(str(tmp_path / "x1.csv"), exclude_dirs=True)
        assert df.height == 1

    def test_exclude_path_patterns_still_applies(self, tmp_path):
        self._tree(tmp_path)
        df = pl.read_csv(str(tmp_path / "{name}"), exclude_path_patterns="x2.csv")
        assert df["name"].to_list() == ["x1.csv"]


class TestLineFilterAndIncludeLine:
    def _write(self, tmp_path, name, text):
        (tmp_path / name).write_text(text)

    def test_line_filter(self, tmp_path):
        self._write(tmp_path, "tr1.log", "# comment\na b c\n")
        self._write(tmp_path, "tr2.log", "# comment\nd e f\n")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"),
            separator=" ",
            has_header=False,
            line_filter=lambda line: line.str.starts_with("#").not_(),
        ).collect()

        assert df.height == 2
        assert set(df["field_0"]) == {"a", "d"}

    def test_line_filter_receives_line_expr(self, tmp_path):
        # confirms fpathlib calls line_filter(pl.col("_line")) itself,
        # rather than the caller needing to reference any column by name
        self._write(tmp_path, "tr1.log", "keep\ndrop\n")

        calls = []

        def predicate(line):
            calls.append(line)
            return line != "drop"

        df = pl.scan_txt(
            str(tmp_path / "tr1.log"),
            separator=None,
            has_header=False,
            line_filter=predicate,
        ).collect()

        assert len(calls) == 1
        assert isinstance(calls[0], pl.Expr)
        assert list(df["line"]) == ["keep"]

    def test_include_line_with_separator(self, tmp_path):
        self._write(tmp_path, "tr1.log", "a b c\n")

        df = pl.scan_txt(
            str(tmp_path / "tr1.log"),
            separator=" ",
            has_header=False,
            include_line="raw",
        ).collect()

        assert "raw" in df.columns
        assert "_line" not in df.columns
        assert df["raw"].item() == "a b c"

    def test_no_separator_no_include_line_defaults_to_line(self, tmp_path):
        self._write(tmp_path, "tr1.log", "hello\n")

        df = pl.scan_txt(
            str(tmp_path / "tr1.log"), separator=None, has_header=False
        ).collect()

        assert "line" in df.columns
        assert "_line" not in df.columns
        assert df["line"].item() == "hello"

    def test_no_separator_include_line_custom_name(self, tmp_path):
        self._write(tmp_path, "tr1.log", "hello\n")

        df = pl.scan_txt(
            str(tmp_path / "tr1.log"),
            separator=None,
            has_header=False,
            include_line="raw",
        ).collect()

        assert "raw" in df.columns
        assert "line" not in df.columns
        assert "_line" not in df.columns
        assert df["raw"].item() == "hello"

    def test_include_line_and_include_file_paths_together(self, tmp_path):
        # Uses an expandable pattern (not a plain literal path) so
        # join_metadata actually runs and drops "_fname" -- see the
        # separate, pre-existing "_fname leaks for non-expandable input"
        # issue this surfaced, which is unrelated to include_line/
        # line_filter and not fixed here.
        (tmp_path / "tr1").mkdir()
        self._write(tmp_path / "tr1", "x.log", "a b\n")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}/x.log"),
            separator=" ",
            has_header=False,
            include_line="raw",
            include_file_paths="source",
        ).collect()

        assert set(df.columns) >= {"raw", "source", "field_0", "field_1", "n"}
        assert "_line" not in df.columns
        assert "_fname" not in df.columns


class TestStripInitialSpaces:
    # Two matched files, so scan_txt takes the multi-file path that infers
    # the schema from a single sample file (source[0]) -- the sample must
    # honor strip_initial_spaces too, or its field count won't match.
    @pytest.fixture
    def indented(self, tmp_path):
        for n in (1, 2):
            (tmp_path / f"tr{n}.log").write_text("  1 2\n  3 4\n")
        return str(tmp_path / "tr{n:d}.log")

    def test_strips_by_default(self, indented):
        df = pl.read_txt(indented)

        assert set(df.columns) == {"n", "field_0", "field_1"}
        assert df.height == 4
        assert sorted(df["field_0"]) == [1, 1, 3, 3]

    def test_disabled_keeps_leading_empty_field(self, indented):
        df = pl.read_txt(indented, strip_initial_spaces=False)

        assert set(df.columns) == {"n", "field_0", "field_1", "field_2"}
        assert df.height == 4
        assert list(df["field_0"]) == [""] * 4
        assert sorted(df["field_1"]) == [1, 1, 3, 3]


class TestExpandedFPathToPolars:
    def test_none_metadata_becomes_empty_columns(self, tmp_path):
        # expand(..., require_metadata=False) on a pattern with no
        # named captures leaves metadata=None for every match -- to_polars()
        # used to crash on `**None` there; it should just produce a frame
        # with no metadata columns instead.
        (tmp_path / "a.log").write_text("data\n")
        (tmp_path / "b.log").write_text("data\n")

        ex = fpathlib.expand(str(tmp_path / "*.log"), require_metadata=False)
        df = ex.to_polars()

        assert df.columns == ["fname"]
        assert df.height == 2

    def test_capture_named_fname_is_rejected(self, tmp_path):
        # The capture used to overwrite the "fname" path column.
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "x.csv").write_text("a,b,c\n")

        ex = fpathlib.expand(str(tmp_path / "data/{fname}"))
        with pytest.raises(ValueError, match="reserved"):
            ex.to_polars()

    def test_mixed_none_and_real_metadata(self, tmp_path):
        (tmp_path / "trX").mkdir()
        (tmp_path / "trX" / "jobY.log").write_text("bad\n")
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "job1.log").write_text("good\n")

        ex = fpathlib.expand(
            str(tmp_path / "tr{trajectory:d}/job{job:d}.log"),
            require_metadata=False,
        )
        df = ex.to_polars()

        assert set(df.columns) == {"fname", "trajectory", "job"}
        assert df["trajectory"].null_count() == 1


class TestScanTxtValidateSchema:
    def _write(self, tmp_path, name, line):
        (tmp_path / name).write_text(line + "\n")

    def test_default_raises_on_extra_fields(self, tmp_path):
        # sample file (tr1) has 3 fields; tr3 has 4 -- without validation
        # the extra field would be silently dropped instead of erroring.
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "a b c")
        self._write(tmp_path, "tr3.log", "p q r s")

        with pytest.raises(ValueError, match="field count mismatch"):
            pl.scan_txt(
                str(tmp_path / "tr{n:d}.log"),
                separator=" ",
                has_header=False,
            ).collect()

    def test_validate_schema_false_silently_truncates(self, tmp_path):
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "a b c")
        self._write(tmp_path, "tr3.log", "p q r s")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"),
            separator=" ",
            has_header=False,
            validate_schema=False,
        ).collect()

        assert set(df.columns) == {"field_0", "field_1", "field_2", "n"}
        row = df.filter(pl.col("n") == 3)
        assert row["field_2"].item() == "r"  # "s" silently dropped

    def test_consistent_fields_do_not_raise(self, tmp_path):
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "d e f")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"),
            separator=" ",
            has_header=False,
        ).collect()

        assert df.height == 2

    def test_fewer_fields_raises_regardless_of_validate_schema(self, tmp_path):
        # A file with fewer fields than the sample already fails via
        # polars' own out-of-bounds list access -- confirm that still
        # happens with validate_schema explicitly disabled too.
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "a b")

        with pytest.raises(pl.exceptions.ComputeError):
            pl.scan_txt(
                str(tmp_path / "tr{n:d}.log"),
                separator=" ",
                has_header=False,
                validate_schema=False,
            ).collect()

    def test_default_raises_on_fewer_fields(self, tmp_path):
        # One file has 3 fields, the other 2. Whichever becomes the sample,
        # the other is a mismatch -- and the reported range is the same
        # either way. Without this check, a sample with more fields than a
        # sibling only failed at collect time, with polars' generic
        # out-of-bounds error from list.get().
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "a b")

        with pytest.raises(ValueError, match="between 2 and 3 fields"):
            pl.scan_txt(
                str(tmp_path / "tr{n:d}.log"),
                separator=" ",
                has_header=False,
            )

    def test_validation_pass_uses_streaming_engine(self, tmp_path, monkeypatch):
        # The validation pass reads every matched file. Collected in memory
        # it holds every file's split lines at once -- several times the
        # size of the data -- while the streaming engine aggregates as it
        # goes. Check that every collect() scan_txt makes over more than one
        # file uses the streaming engine.
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "d e f")
        self._write(tmp_path, "tr3.log", "g h i")

        engines = []
        collect = pl.LazyFrame.collect

        def spy(self, *args, **kwargs):
            # polars lists a scan's sources in full for two files and as
            # "[first, ... N other sources]" beyond that; match either form.
            scans = [line for line in self.explain().splitlines() if "SCAN" in line]
            if any(
                line.count(str(tmp_path)) > 1 or "other source" in line
                for line in scans
            ):
                engines.append(kwargs.get("engine", "auto"))
            return collect(self, *args, **kwargs)

        monkeypatch.setattr(pl.LazyFrame, "collect", spy)
        pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"),
            separator=" ",
            has_header=False,
        )

        assert engines, "expected a validation pass over all matched files"
        assert set(engines) == {"streaming"}

    def test_usecols_bypasses_validate_schema(self, tmp_path):
        # Known limitation, not (yet) a bug: the validate_schema check only
        # runs when the field set comes from schema inference (usecols is
        # None). When usecols is given, n_fields/fields are built directly
        # from it instead, so the check is structurally unreachable -- a
        # real mismatch goes uncaught even with validate_schema=True.
        self._write(tmp_path, "tr1.log", "a b c")
        self._write(tmp_path, "tr2.log", "a b c")
        self._write(tmp_path, "tr3.log", "p q r s")

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"),
            separator=" ",
            has_header=False,
            usecols=[0, 1],
            validate_schema=True,
        ).collect()

        assert set(df.columns) == {"field_0", "field_1", "n"}
        assert df.height == 3


class TestMetadataJoinOrder:
    def test_maintain_order_true_keeps_file_and_line_order(self, tmp_path):
        # With maintain_order=True the metadata join keeps the scan's row
        # order (file by file, line by line) under the streaming engine too.
        # Without it, polars' streaming join splits and interleaves the rows
        # of different files -- 8 files of 2000 lines were reordered in 10
        # out of 10 trials -- while the in-memory engine only happens to keep
        # the order, which polars doesn't guarantee either.
        for n in range(8):
            lines = "".join(f"{n} {i} x\n" for i in range(2000))
            (tmp_path / f"tr{n}.log").write_text(lines)

        lf = pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"), separator=" ", maintain_order=True
        )
        streamed = lf.collect(engine="streaming")

        assert streamed.equals(lf.collect(engine="in-memory"))

        # Each file's rows are contiguous and in line order.
        assert streamed["n"].rle().struct.field("len").to_list() == [2000] * 8
        in_line_order = streamed.group_by("n", maintain_order=True).agg(
            pl.col("field_1").diff().drop_nulls().eq(1).all()
        )
        assert in_line_order["field_1"].all()


    def _spy_join_order(self, monkeypatch):
        # Record the maintain_order each polars join is called with.
        orders = []
        join = pl.LazyFrame.join

        def spy(self, *args, **kwargs):
            orders.append(kwargs.get("maintain_order"))
            return join(self, *args, **kwargs)

        monkeypatch.setattr(pl.LazyFrame, "join", spy)
        return orders

    def test_maintain_order_defaults_to_polars(self, tmp_path, monkeypatch):
        # No order is requested by default (polars' own default, None).
        (tmp_path / "tr1.log").write_text("a b\n")
        (tmp_path / "tr2.log").write_text("c d\n")
        orders = self._spy_join_order(monkeypatch)

        pl.scan_txt(str(tmp_path / "tr{n:d}.log"), separator=" ").collect()

        assert orders == [None]

    def test_maintain_order_can_be_overridden(self, tmp_path, monkeypatch):
        (tmp_path / "tr1.log").write_text("a b\n")
        (tmp_path / "tr2.log").write_text("c d\n")
        orders = self._spy_join_order(monkeypatch)

        df = pl.scan_txt(
            str(tmp_path / "tr{n:d}.log"), separator=" ", maintain_order=True
        ).collect()

        assert orders == ["left"]
        assert df.height == 2

    def test_maintain_order_without_metadata_is_not_passed_to_polars(self, tmp_path):
        # A plain path has no metadata to join; maintain_order must still be
        # consumed here rather than reach polars.scan_csv, which rejects it.
        (tmp_path / "a.log").write_text("a b\n")

        df = pl.scan_txt(
            str(tmp_path / "a.log"), separator=" ", maintain_order=True
        ).collect()

        assert df.height == 1

    @pytest.mark.parametrize("value", ["left", "none", None, 1])
    def test_maintain_order_must_be_bool(self, tmp_path, value):
        (tmp_path / "tr1.log").write_text("a b\n")
        (tmp_path / "tr2.log").write_text("c d\n")

        with pytest.raises(TypeError, match="maintain_order must be True or False"):
            pl.scan_txt(
                str(tmp_path / "tr{n:d}.log"), separator=" ", maintain_order=value
            )


class TestJoinMetadataGuard:
    def test_correct_order_works(self, tmp_path):
        # sanity check: scan_csv (which stacks @accepts_fpath outer,
        # @join_metadata inner, correctly) actually joins metadata for an
        # expandable pattern.
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "x.csv").write_text("a,b\n")

        df = pl.scan_csv(
            str(tmp_path / "tr{n:d}/x.csv"), has_header=False
        ).collect()
        assert "n" in df.columns

    def test_misordered_decorators_raise(self, tmp_path):
        # join_metadata must be the *inner* decorator (closer to `def`),
        # with @accepts_fpath outside it, so `source` is already resolved by
        # the time join_metadata's wrapper runs. Reproduce the opposite
        # (join_metadata applied with no expansion having happened at all)
        # and confirm it fails loudly rather than silently joining nothing.
        (tmp_path / "tr1").mkdir()
        (tmp_path / "tr1" / "x.csv").write_text("a,b\n")

        def raw_scan_csv(source, *args, **kwargs):
            return pl._polars.scan_csv(
                source, include_file_paths="_fname", *args, **kwargs
            )

        broken = pl.join_metadata(raw_scan_csv)

        with pytest.raises(RuntimeError, match="unexpanded pattern"):
            broken(str(tmp_path / "tr{n:d}/x.csv"), has_header=False).collect()

    def test_non_expandable_input_does_not_raise(self, tmp_path):
        # A literal path/plain glob is correctly *not* an ExpandedFPath and
        # is_expandable() is False for it too -- the guard must not treat
        # this as a misordering error, since there was never any metadata
        # to join in the first place.
        (tmp_path / "x.csv").write_text("a,b\n")

        def raw_scan_csv(source, *args, **kwargs):
            return pl._polars.scan_csv(
                source, include_file_paths="_fname", *args, **kwargs
            )

        wrapped = pl.join_metadata(raw_scan_csv)
        df = wrapped(str(tmp_path / "x.csv"), has_header=False).collect()
        assert "_fname" not in df.columns
