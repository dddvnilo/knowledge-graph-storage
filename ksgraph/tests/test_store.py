"""Reading the manifest and the RDF files it lists (ksgraph/store.py)."""

from pathlib import Path

import pytest
from rdflib import URIRef

from ksgraph.store import MANIFEST, StoreFileError, load_dataset, parse_rdf_file, read_manifest

TRIG = """@prefix ex: <urn:ex:> .
ex:g1 { ex:a ex:p ex:b . }
ex:g2 { ex:a ex:p ex:c . ex:c ex:p ex:d . }
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class TestParseRdfFile:
    def test_trig_is_split_into_its_named_graphs(self, tmp_path):
        result = parse_rdf_file(write(tmp_path / "x.trig", TRIG))
        assert [(iri, len(g)) for iri, g in result] == [("urn:ex:g1", 1), ("urn:ex:g2", 2)]

    def test_trig_triples_outside_graphs_need_a_target(self, tmp_path):
        path = write(tmp_path / "x.trig", TRIG + "ex:x ex:p ex:y .\n")
        with pytest.raises(StoreFileError, match="outside named graphs"):
            parse_rdf_file(path)
        assert len(dict(parse_rdf_file(path, "urn:ex:default"))["urn:ex:default"]) == 1

    def test_single_graph_formats_need_a_target(self, tmp_path):
        path = write(tmp_path / "x.ttl", "<urn:ex:a> <urn:ex:p> <urn:ex:b> .\n")
        with pytest.raises(StoreFileError, match="give a target graph"):
            parse_rdf_file(path)
        [(iri, g)] = parse_rdf_file(path, "urn:ex:g")
        assert (iri, len(g)) == ("urn:ex:g", 1)

    def test_unknown_extension_and_syntax_errors_name_the_file(self, tmp_path):
        with pytest.raises(StoreFileError, match="unknown RDF file extension"):
            parse_rdf_file(write(tmp_path / "x.txt", ""))
        broken = write(tmp_path / "broken.trig", "@prefix ex: <urn:ex:> .\nex:g { ex:a ex:p }\n")
        with pytest.raises(StoreFileError, match="broken.trig: cannot parse as trig"):
            parse_rdf_file(broken)


class TestReadManifest:
    def test_entries_expand_in_manifest_order_with_sorted_matches(self, tmp_path):
        write(tmp_path / "onto" / "o.ttl", "<urn:ex:a> <urn:ex:p> <urn:ex:b> .\n")
        write(tmp_path / "data" / "b.trig", TRIG)
        write(tmp_path / "data" / "sub" / "a.trig", TRIG)
        manifest = write(tmp_path / "store.toml", '[[load]]\nfiles = "onto/*.ttl"\ngraph = "urn:ex:onto"\n\n'
                                                  '[[load]]\nfiles = "data/**/*.trig"\n')
        files = read_manifest(manifest, root=tmp_path)
        assert [(p.relative_to(tmp_path).as_posix(), g) for p, g in files] == [
            ("onto/o.ttl", "urn:ex:onto"), ("data/b.trig", None), ("data/sub/a.trig", None)]

    def test_pattern_without_matches_warns_but_does_not_fail(self, tmp_path, capsys):
        manifest = write(tmp_path / "store.toml", '[[load]]\nfiles = "data/**/*.trig"\n')
        assert read_manifest(manifest, root=tmp_path) == []
        assert "matches no files" in capsys.readouterr().err

    def test_invalid_manifests_are_rejected(self, tmp_path):
        with pytest.raises(StoreFileError, match="Manifest not found"):
            read_manifest(tmp_path / "missing.toml", root=tmp_path)
        with pytest.raises(StoreFileError, match="bad.toml"):
            read_manifest(write(tmp_path / "bad.toml", "[[load]\n"), root=tmp_path)
        with pytest.raises(StoreFileError, match="has no `files`"):
            read_manifest(write(tmp_path / "nofiles.toml", '[[load]]\ngraph = "urn:ex:g"\n'), root=tmp_path)


class TestLoadDataset:
    def test_several_files_can_fill_one_graph(self, tmp_path):
        write(tmp_path / "a.trig", "@prefix ex: <urn:ex:> .\nex:g { ex:a ex:p ex:b . }\n")
        write(tmp_path / "b.trig", "@prefix ex: <urn:ex:> .\nex:g { ex:a ex:p ex:b . ex:b ex:p ex:c . }\n")
        manifest = write(tmp_path / "store.toml", '[[load]]\nfiles = "*.trig"\n')
        ds = load_dataset(manifest, root=tmp_path)
        assert len(ds.graph(URIRef("urn:ex:g"))) == 2          # the repeated triple is stored once

    def test_repository_store_loads(self):
        graphs = {str(g.identifier) for g in load_dataset(MANIFEST).graphs() if len(g)}
        assert "https://example.org/ks" in graphs
        assert "https://example.org/data/meta/qm-expert-T1-v1" in graphs
