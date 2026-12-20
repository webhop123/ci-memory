import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

WITHOUT_PYG = {"torch_geometric": None, "torch_geometric.data": None}
with patch.dict(sys.modules, WITHOUT_PYG):
    from graph_export import edge_index, export_graph


def test_core_works_without_pyg():
    with patch.dict(sys.modules, WITHOUT_PYG):
        assert edge_index([(1, 2), (3, 4)]) == [[1, 3], [2, 4]]


def test_missing_extra_is_reported_on_use():
    with patch.dict(sys.modules, WITHOUT_PYG), pytest.raises(ModuleNotFoundError):
        export_graph([])


def test_export_with_pyg(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch_geometric", SimpleNamespace())
    backend = SimpleNamespace(Data=SimpleNamespace)
    monkeypatch.setitem(sys.modules, "torch_geometric.data", backend)
    assert export_graph([(3, 2)]).edge_index == [[3], [2]]
