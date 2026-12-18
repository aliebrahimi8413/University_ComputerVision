
from pathlib import Path
from graphviz import Digraph

def create_tree(directory, graph, parent=None):
    directory = Path(directory)

    node_id = str(directory.resolve())

    graph.node(
        node_id,
        directory.name,
        shape="folder"
    )

    if parent is not None:
        graph.edge(parent, node_id)

    for item in sorted(directory.iterdir()):
        if item.is_dir():
            create_tree(item, graph, node_id)
        else:
            file_id = str(item.resolve())

            graph.node(
                file_id,
                item.name,
                shape="note"
            )

            graph.edge(node_id, file_id)


root = Path(r"E:\University\term 7\ComputerVision\Exercises & Projects\Project")

dot = Digraph("Directory_Tree")
dot.attr(rankdir="TB")

create_tree(root, dot)

dot.render("directory_structure", format="png", cleanup=True)

print("Diagram created successfully!")
