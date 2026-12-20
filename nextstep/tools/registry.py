class ToolRegistry:
    def __init__(self): self._tools={}
    def register(self,name,fn):
        if name in self._tools: raise ValueError("Duplicate tool")
        self._tools[name]=fn
    def get(self,name):
        if name not in self._tools: raise PermissionError("Tool not allowed")
        return self._tools[name]
    def names(self): return sorted(self._tools)
