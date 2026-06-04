import importlib.metadata as m

def version_cmd():
    try:
        print(m.version("orvyx"))
    except Exception:
        print("❌ Version introuvable")