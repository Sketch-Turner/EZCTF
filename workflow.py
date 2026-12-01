from node import *
from module import *
from target import Target
from history import History
from queue import Empty
import json

class Workflow:
    def __init__(self):
        """
        Initialize an empty workflow.
        """
        self.nodes = []
        self.edges = []
        self.targets = [] # target nodes
        self.history = [] # global history logs

    def add_node(self, type: str, source: object, x: int = 0, y: int = 0) -> Node:
        """
        Add a node to the workflow.

        Args:
            type (str): Type of node to create. Supported values are TARGET, FILTER, and MODULE.
            source (object): Source object used to initialize the node.
            x (int): X-coordinate position of the node.
            y (int): Y-coordinate position of the node.

        Returns:
            Node: Newly created workflow node.

        Raises:
            ValueError: If the provided node type is unsupported.
        """
        match type.upper():
            case "TARGET":
                node = TargetNode(source, x, y)
                self.targets.append(node)

            case "FILTER":
                node = FilterNode(source, x, y)

            case "DISPLAY":
                node = DisplayNode(source, x, y)

            case "MODULE":
                node = ModuleNode(source, x, y)

            case _:
                raise ValueError(f"Unknown node type: {type}")

        self.nodes.append(node)

        return node

    def remove_node(self, node_id: str):
        """
        Remove a node and its connected edges from the workflow.

        Args:
            node_id (str): ID of the node to remove.
        """
        self.nodes = [
            node for node in self.nodes
            if node.id != node_id
        ]

        self.targets = [
            node for node in self.nodes
            if node.type == "TARGET"
        ]

        # remove connected edges
        self.edges = [
            edge for edge in self.edges
            if edge.source.id != node_id
            and edge.destination.id != node_id
        ]

    def get_node(self, node_id: str) -> Node:
        """
        Retrieve a node by its ID.

        Args:
            node_id (str): ID of the node to retrieve.

        Returns:
            Node: Node with the matching ID.

        Raises:
            ValueError: If no node with the given ID exists.
        """
        for node in self.nodes:
            if node.id == node_id:
                return node

        raise ValueError(f"Node not found: {node_id}")

    def add_edge(self, source_id: str, destination_id: str) -> Edge:
        """
        Add an edge between two workflow nodes.

        Args:
            source_id (str): ID of the source node.
            destination_id (str): ID of the destination node.

        Returns:
            Edge: Newly created edge connecting the nodes.
        """
        source = self.get_node(source_id)
        destination = self.get_node(destination_id)

        edge = Edge(
            source,
            destination
        )

        self.edges.append(edge)
        source._out.append(edge)
        destination._in.append(edge)

        return edge

    def remove_edge(self, edge_id: str):
        """
        Remove an edge from the workflow.

        Args:
            edge_id (str): ID of the edge to remove.
        """
        edge = next(
            edge for edge in self.edges
            if edge.id == edge_id
        )

        edge.source._out.remove(edge)
        edge.destination._in.remove(edge)

        self.edges.remove(edge)

    def get_nodes(self) -> list[dict]:
        """
        Get all workflow nodes as dictionaries.

        Returns:
            list[dict]: List of serialized workflow nodes.
        """
        return [
            node.to_dict()
            for node in self.nodes
        ]

    def get_edges(self) -> list[dict]:
        """
        Get all workflow edges as dictionaries.

        Returns:
            list[dict]: List of serialized workflow edges.
        """
        return [
            edge.to_dict()
            for edge in self.edges
        ]

    def to_dict(self) -> dict:
        """
        Convert the workflow to a dictionary.

        Returns:
            dict: Serialized workflow containing nodes and edges.
        """
        return {
            "nodes": self.get_nodes(),
            "edges": self.get_edges()
        }

    def get_root_id(self, ip: str, targets:list[Target]) -> str | None:
        """
        Find the workflow target node ID for an IP address.

        Args:
            ip (str): Target IP address.
            targets (list[Target]): List of target objects.

        Returns:
            str | None: Matching target node ID, or None if no match is found.
        """
        for t in targets:
            tgt = t.target
            if isinstance(tgt, str):
                if ip == tgt:
                    return t.id

        return None

    def run(self, targets:list[Target]):
        """
        Execute the workflow starting from each target node.

        Args:
            targets (list[Target]): List of target objects.
        """
        for t in self.targets:
            ip_list = t.get_ips()

            for ip in ip_list:
                root_id = self.get_root_id(ip, targets)
                History.write(root_id=root_id, source_id=root_id, message="Workflow started")
                for node in t.get_next():
                    self.dfs(node, {'target':ip, 'root_id':root_id})
                History.write(root_id=root_id, source_id=root_id, message="Workflow complete")

    def dfs(self, node: Node, input: dict):
        """
        Recursively execute workflow nodes using depth-first traversal.

        Args:
            node (Node): Current workflow node to execute.
            input (dict): Input data passed into the node.
        """
        input['source_id'] = node.id
        output = node.run(input)

        if output is None or len(output) == 0:
            return

        next = node.get_next()
        if len(next) == 0:
            return

        outputs = [output]

        # Split on multi-output
        if node.type == 'MODULE':
            for module_out in node._module._outputs:
                if module_out.properties:
                    outputs = [
                        {k: v for k, v in data.items() if k != module_out.name} | value
                        for data in outputs
                        for value in output[module_out.name]
                    ]

        for data in outputs:
            for n in next:
                self.dfs(n, data)

    def update_targets(self, target_pool:list):
        """
        Updates any TARGET node with multiple targets to match `target_pool`. 

        Args:
            target_pool (list): List of all targets.
        """
        for node in self.targets:
            if isinstance(node._target.target, list):
                node._target.target = target_pool
                node._target.name = target_pool

    def sync_history(self, targets:list[Target]):
        """
        Syncs target history.

        Args:
            targets (list[Target]): List of active targets.
        """
        while True:
            log = History.read()
            self.history.append(log)
            target = None
            for t in targets:
                if t.id == log.root_id:
                    target = t
                    break
            if target:
                target._history.put(log)

    def get_target_history(self, target_id: str, targets:list[Target]) -> list:
        """
        Retrieve and remove all pending history entries for a Target.

        Args:
            target_id (str): ID of the Target whose history should be retrieved.
            targets (list[Target]): List of active targets.

        Returns:
            List of history log entries for the Target.
        """
        logs = []
        target = None
        for t in targets:
            if t.id == target_id:
                target = t
                break
        if target:
            while True:
                try:
                    logs.append(target._history.get_nowait().__dict__)
                except Empty:
                    break

        return logs

    def export(self)->dict:
        """
        Exports object data.

        Returns:
            dict: Object data
        """
        return self.__dict__

    def save(self)->bytes:
        """
        Records the current workflow configuration.

        Returns:
            bytes: Save data.
        """
        return json.dumps(WorkflowState(self).dump(), indent=4).encode("utf-8")

class WorkflowState:
    types = [Workflow, Target, History.Log, Module, ModuleInput, ModuleOutput, Filter, Display, TargetNode, ModuleNode, FilterNode, DisplayNode, Edge]

    def __init__(self, root):
        self.objects = {
            cls.__name__: []
            for cls in self.types
        }

        self._ids = {}
        self._next_id = 0

        self.export(root)

    def export(self, value, path="root"):
        """
        TODO
        """
        if type(value) in self.types:
            if id(value) in self._ids:
                return self._ids[id(value)]

            object_id = f"OBJECT_{self._next_id}"
            self._next_id += 1
            self._ids[id(value)] = object_id

            data = {
                "OBJECT_ID": object_id
            }

            self.objects[type(value).__name__].append(data)

            exported = value.export()

            for key, item in exported.items():
                data[key] = self.export(item, f"{path}.{key}")

            return object_id

        if isinstance(value, dict):
            return {
                key: self.export(item, f"{path}[{key!r}]")
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple, set)):
            return [
                self.export(item, f"{path}[{i}]")
                for i, item in enumerate(value)
            ]

        if not isinstance(value, (str, int, float, bool, type(None))):
            raise TypeError(
                f"Unsupported type at {path}: "
                f"{type(value).__name__} = {value!r}"
            )

        return value

    def dump(self):
        return self.objects
