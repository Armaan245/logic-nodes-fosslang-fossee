GATE_LOGIC = {
    "AND": lambda inputs: int(all(inputs)),
    "OR": lambda inputs: int(any(inputs)),
    "NOT": lambda inputs: int(not inputs[0]),
    "NAND": lambda inputs: int(not all(inputs)),
    "NOR": lambda inputs: int(not any(inputs)),
    "XOR": lambda inputs: int(inputs[0] ^ inputs[1]),
    "XNOR": lambda inputs: int(not (inputs[0] ^ inputs[1])),
}


def evaluate_scene(scene) -> dict:
    """Evaluates all nodes in a NodeScene with cycle detection."""
    edge_map = {}
    for edge in scene.edges:
        edge_map[(edge.dst_node.node_id, edge.dst_input_idx)] = edge.src_node

    memo = {}
    visiting = set()

    def eval_node(node):
        nid = node.node_id
        if nid in memo:
            return memo[nid]
        if nid in visiting:
            return "LOOP"

        if node.node_type == "Input":
            val = int(bool(node.value))
            node.status_text = f"Out: {val}"
            memo[nid] = val
            return val

        visiting.add(nid)
        inputs = []
        has_loop = False
        missing = False

        for idx in range(node.input_count):
            src = edge_map.get((nid, idx))
            if src is None:
                missing = True
                inputs.append(None)
                continue
            val = eval_node(src)
            if val == "LOOP":
                has_loop = True
            elif val is None:
                missing = True
            inputs.append(val)

        visiting.remove(nid)

        if has_loop:
            node.status_text = "ERR: LOOP"
            memo[nid] = "LOOP"
            return "LOOP"

        if missing:
            node.status_text = "Pin: --"
            memo[nid] = None
            return None

        if node.node_type in GATE_LOGIC:
            result = GATE_LOGIC[node.node_type](inputs)
            node.status_text = f"Out: {result}"
            memo[nid] = result
            return result

        if node.node_type in ("Output", "Write Output"):
            result = inputs[0]
            node.status_text = f"Val: {result}"
            memo[nid] = result
            return result

        return None

    results = {}
    for nid, node in scene.nodes.items():
        results[nid] = eval_node(node)
        node.update()
    return results