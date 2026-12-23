import sys; sys.path.insert(0,"/app"); import inspect, bar
src=inspect.getsource(bar); i=src.index('<vertex x="'); print(src[src.rfind("\ndef ",0,i):i][:300])
