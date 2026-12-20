from nextstep.agent.graph import NextStepGraph

class AgentHarness:
    """Public entry point; delegates the request lifecycle to the workflow graph."""
    def __init__(self):
        self.graph = NextStepGraph()

    def run(self, request):
        return self.graph.invoke(request)
