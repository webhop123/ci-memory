from torch_geometric.data import Data


def export_graph(edges):
    return Data(edge_index=edge_index(edges))


def edge_index(edges):
    return [[src for src, _ in edges], [dst for _, dst in edges]]
