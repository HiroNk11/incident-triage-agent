"""Programmed oracle for pipeline smoke tests. No simulated tokens, costs or scores."""
import json

from benchmark.cases import reference_source


class OfflineProvider:
    model = "offline-scripted-oracle"

    def __init__(self):
        self.index = 0

    def complete(self, messages, schemas, max_tokens):
        actions = [("read_file", {"path": "orders.py"}), ("run_tests", {}),
                   ("write_file", {"path": "orders.py", "content": reference_source()}),
                   ("run_tests", {})]
        index = self.index
        self.index += 1
        if index < len(actions):
            name, args = actions[index]
            message = {"role": "assistant", "tool_calls": [{"id": f"offline_{index}",
                "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}
        else:
            message = {"role": "assistant", "content": "Offline oracle applied; pipeline check only."}
        return {"message": message, "input_tokens": 0, "output_tokens": 0}

    def complete_structured(self, messages, schema, max_tokens):
        self.index += 1
        return {"message": {"role": "assistant", "content": json.dumps({"content": reference_source()})},
                "input_tokens": 0, "output_tokens": 0}
